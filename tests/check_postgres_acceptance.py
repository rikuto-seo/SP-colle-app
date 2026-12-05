"""Start a NEW loopback PostgreSQL cluster; never read .env or accept a remote DSN."""
import importlib.util
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import patch

os.environ.setdefault('SECRET_KEY','synthetic-postgres-acceptance')
from test_guest_flow import guest_app
from test_trade_marketplace import seed
from extensions import db
from models import User, UserPhoto, PhotoSaveReceipt
from sqlalchemy import text
from alembic.operations import Operations
from alembic.migration import MigrationContext


def main():
    binaries=Path('C:/Program Files/PostgreSQL/17/bin')
    root=Path(tempfile.mkdtemp(prefix='spcolle-postgres-acceptance-'))
    data=root/'data'
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    def run(name,*args):
        # File handles avoid Windows postgres children retaining capture_output pipes.
        with (root/'tools.log').open('ab') as log:
            result=subprocess.run([str(binaries/(name+'.exe')),*map(str,args)],stdout=log,stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),timeout=60)
        if result.returncode:
            raise RuntimeError(f'{name} failed; see {root / "tools.log"}')
    run('initdb','-D',data,'-U','spcolle_test','--auth-local=trust','--auth-host=trust','--no-locale','-E','UTF8')
    started=False;app=None;results=[]
    try:
        run('pg_ctl','-D',data,'-l',root/'postgres.log','-o',f'-h 127.0.0.1 -p {port} -F','-w','start');started=True
        # This URI is constructed here for the new disposable cluster, never from configuration.
        uri=f'postgresql+psycopg2://spcolle_test@127.0.0.1:{port}/postgres'
        app=guest_app(uri)
        migration_path=Path(__file__).resolve().parents[1]/'migrations/versions/e7a4b920c631_photo_save_receipts.py'
        spec=importlib.util.spec_from_file_location('receipt_acceptance',migration_path)
        migration=importlib.util.module_from_spec(spec);spec.loader.exec_module(migration)
        with app.app_context():
            assert db.engine.dialect.name=='postgresql'
            seed()
            PhotoSaveReceipt.__table__.drop(db.engine)
            def snapshot():
                return {name:db.session.execute(text(f'SELECT * FROM {name} ORDER BY id')).all()
                        for name in ('users','photos','user_photos')}
            before=snapshot()
            db.session.rollback()
            with db.engine.begin() as connection:
                with Operations.context(MigrationContext.configure(connection)): migration.upgrade()
            assert snapshot()==before
            results.append(dict(test='migration_preserves_existing_rows',passed=True))

        def client(uid):
            c=app.test_client()
            with c.session_transaction() as s: s['_user_id']=str(uid);s['_fresh']=True
            return c
        def token(uid):
            html=client(uid).get('/add/hinatazaka').get_data(as_text=True)
            return re.search(r'name="operation_token" value="([^"]+)"',html)[1]
        def payload(tok):
            return dict(operation_token=tok,rows=[dict(member='メンバーA',costume='2026年 春の制服',photo_type='ヨリ',quantity=2)])
        def save(uid,tok):
            response=client(uid).post('/add/hinatazaka/batch',json=payload(tok))
            assert response.status_code==200, response.status_code
            return response.json
        shared=token(300)
        with ThreadPoolExecutor(max_workers=8) as pool:
            responses=list(pool.map(lambda _:save(300,shared),range(8)))
        with app.app_context():
            assert UserPhoto.query.filter_by(user_id=300,photo_id=1001).one().quantity==2
            assert sum(bool(r.get('duplicate')) for r in responses)==7
            assert PhotoSaveReceipt.query.filter_by(user_id=300).count()==2
        results.append(dict(test='eight_concurrent_replays_save_once',passed=True))

        tokens=[token(100) for _ in range(8)]
        with ThreadPoolExecutor(max_workers=8) as pool: list(pool.map(lambda t:save(100,t),tokens))
        with app.app_context():
            assert UserPhoto.query.filter_by(user_id=100,photo_id=1001).one().quantity==18
            assert PhotoSaveReceipt.query.filter_by(user_id=100).count()==9
        results.append(dict(test='eight_distinct_saves_have_no_lost_update',passed=True))

        held=Event();release=Event();tok=token(100)
        def hold_lock():
            with app.app_context(), db.engine.begin() as connection:
                connection.execute(text('SELECT id FROM users WHERE id=100 FOR UPDATE'))
                held.set();assert release.wait(10)
        with ThreadPoolExecutor(max_workers=2) as pool:
            holder=pool.submit(hold_lock);assert held.wait(10)
            blocked=pool.submit(save,100,tok)
            try:
                assert not Event().wait(.25) and not blocked.done()
            finally: release.set()
            holder.result();blocked.result()
        results.append(dict(test='save_waits_for_parent_row_lock',passed=True))

        tok=token(100)
        with app.app_context():
            quantity=UserPhoto.query.filter_by(user_id=100,photo_id=1001).one().quantity
            receipts=PhotoSaveReceipt.query.count()
        def fail_after_flush():
            db.session.flush()
            raise RuntimeError('synthetic rollback after SQL flush')
        with patch.object(db.session,'commit',side_effect=fail_after_flush):
            assert client(100).post('/add/hinatazaka/batch',json=payload(tok)).status_code==500
        with app.app_context():
            assert UserPhoto.query.filter_by(user_id=100,photo_id=1001).one().quantity==quantity
            assert PhotoSaveReceipt.query.count()==receipts
        save(100,tok)
        results.append(dict(test='failed_transaction_rolls_back_stock_and_receipt_then_retries',passed=True))

        import psycopg2
        connection=psycopg2.connect(host='127.0.0.1',port=port,user='spcolle_test',dbname='postgres')
        try:
            connection.autocommit=True
            with connection.cursor() as cursor:
                cursor.execute((Path(__file__).resolve().parents[1]/'tools/business_metrics_readonly.sql').read_text(encoding='utf-8'))
            results.append(dict(test='readonly_anonymous_aggregate_sql_executes',passed=True))
        finally: connection.close()

        deleting=client(300)
        with patch('routes.user.firebase_auth.delete_user',side_effect=RuntimeError('synthetic identity deletion failure')):
            assert deleting.post('/confirm_delete_final').status_code==200
        with app.app_context():
            assert db.session.get(User,300) is not None
            assert PhotoSaveReceipt.query.filter_by(user_id=300).count()>0
        with deleting.session_transaction() as session:
            assert not session.get('analytics_events')
        with patch('routes.user.firebase_auth.delete_user') as delete_identity, patch('routes.user.os.path.exists',return_value=False):
            assert deleting.post('/confirm_delete_final').status_code==302
            delete_identity.assert_called_once()
        with deleting.session_transaction() as session:
            assert [event['name'] for event in session['analytics_events']]==['account_deleted']
        with app.app_context():
            assert PhotoSaveReceipt.query.filter_by(user_id=300).count()==0
            results.append(dict(test='account_delete_cascades_save_receipts',passed=True))
            before=snapshot()
            db.session.rollback()
            with db.engine.begin() as connection:
                with Operations.context(MigrationContext.configure(connection)):
                    migration.downgrade();migration.upgrade()
            assert snapshot()==before
            results.append(dict(test='migration_roundtrip_preserves_application_data',passed=True))
        (root/'results.json').write_text(json.dumps(dict(postgresql='17',loopback_only=True,synthetic_data_only=True,results=results),indent=2),encoding='utf-8')
        print(json.dumps(dict(output=str(root),results=results)))
    finally:
        if app:
            with app.app_context(): db.session.remove();db.engine.dispose()
        if started: run('pg_ctl','-D',data,'-m','fast','-w','stop')


if __name__=='__main__':main()
