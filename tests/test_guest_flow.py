"""Guest acceptance tests: isolated SQLite, mocked Firebase, never app.py/.env."""
import importlib.util
import re
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('SECRET_KEY', 'guest-isolated-test')

from flask import g
from extensions import db
from models import UserPhoto, PhotoSaveReceipt
from test_trade_marketplace import make_app, seed
from routes.auth import auth_bp
from routes.core import core_bp
from routes.stats import stats_bp
from routes.user import user_bp
from routes.public_catalog import public_catalog_bp
from routes.share import share_bp
from services.guest_flow import safe_next


def guest_app(database_uri='sqlite://'):
    app = make_app(database_uri)
    for bp in (auth_bp, core_bp, stats_bp, user_bp, public_catalog_bp, share_bp):
        app.register_blueprint(bp)
    app.add_url_rule('/lp', 'lp', lambda: app.view_functions['auth.home']())
    return app


class GuestFlowTest(unittest.TestCase):
    def setUp(self):
        self.app = guest_app()
        self.ctx = self.app.app_context(); self.ctx.push()
        seed()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove(); db.drop_all(); db.engine.dispose(); self.ctx.pop()

    def login(self, uid):
        g.pop('_login_user', None)
        with self.client.session_transaction() as session:
            session.pop('_user_id', None)
            if uid:
                session['_user_id'] = str(uid); session['_fresh'] = True

    def token(self, path='/add/hinatazaka'):
        html = self.client.get(path).get_data(as_text=True)
        return re.search(r'name="operation_token" value="([^"]+)"', html)[1]

    def payload(self, token):
        return dict(operation_token=token, rows=[dict(member='メンバーA', costume='2026年 春の制服', photo_type='ヨリ',quantity=2),
            dict(member='メンバーB',costume='ライブ衣装',photo_type='ヒキ',quantity=3)])

    def test_guest_root_public_and_personal_pages(self):
        self.assertIn('アカウント登録なし', self.client.get('/').get_data(as_text=True))
        for path in ('/explore','/explore/hinatazaka','/add/hinatazaka','/want/hinatazaka/add','/trade/hinatazaka'):
            self.assertEqual(self.client.get(path).status_code, 200, path)
        for path in ('/index/hinatazaka','/stats/hinatazaka','/missing/hinatazaka','/want/hinatazaka'):
            html = self.client.get(path).get_data(as_text=True)
            self.assertIn('未ログイン', html)
            self.assertNotIn('PRIVATE-NAME', html)
            self.assertNotIn('0枚', html)
        for endpoint in ('get_members','get_costumes','get_types'):
            response = self.client.get('/'+endpoint+'?group=hinatazaka&member=メンバーA&costume=2026年 春の制服')
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.is_json)

    def test_guest_cannot_read_private_apis_or_write(self):
        original = UserPhoto.query.count()
        for path in ('/get_owned_members?group=hinatazaka','/stats/member/hinatazaka/id/1','/mypage','/admin/photos'):
            self.assertIn(self.client.get(path).status_code, (302,401,403,404))
        for path in ('/add/hinatazaka','/want/hinatazaka/add'):
            self.assertEqual(self.client.post(path,data={'quantity':2}).status_code,401)
        self.assertEqual(self.client.post('/add/hinatazaka/batch',json=self.payload('fake')).status_code,302)
        self.assertEqual(UserPhoto.query.count(), original)

    def test_authentication_continuation_and_setup_do_not_save(self):
        self.client.get('/register?next=/add/hinatazaka')
        original = UserPhoto.query.count()
        with patch('routes.auth.firebase_auth.verify_id_token', return_value=dict(uid='new-guest',email='fixture-new@example.invalid')):
            data = self.client.post('/api/me', headers={'Authorization':'Bearer fixture'}).json
            self.assertFalse(data['is_setup_complete'])
            self.assertEqual(self.client.get('/auth/continue').location,'/first-register')
            self.client.post('/api/setup/username',headers={'Authorization':'Bearer fixture'},json={'username':'ゲスト'})
            self.assertEqual(self.client.get('/auth/continue').location,'/add/hinatazaka')
            self.assertEqual(self.client.get('/auth/continue').location,'/')
        self.assertEqual(UserPhoto.query.count(), original)
        with self.client.session_transaction() as session:
            self.assertEqual([e['name'] for e in session['analytics_events']], ['sign_up'])

    def test_multiple_save_is_atomic_account_bound_and_idempotent(self):
        self.login(300)
        token = self.token()
        data = self.payload(token)
        self.login(200)
        self.assertEqual(self.client.post('/add/hinatazaka/batch',json=data).status_code,409)
        self.login(300)
        response = self.client.post('/add/hinatazaka/batch',json=data)
        self.assertEqual(response.status_code,200)
        self.assertFalse(response.json.get('duplicate',False))
        self.assertEqual(UserPhoto.query.filter_by(user_id=300,photo_id=1001).one().quantity,2)
        self.assertEqual(UserPhoto.query.filter_by(user_id=300,photo_id=1003).one().quantity,3)
        self.assertTrue(self.client.post('/add/hinatazaka/batch',json=data).json['duplicate'])
        self.assertEqual(UserPhoto.query.filter_by(user_id=300,photo_id=1001).one().quantity,2)
        with self.client.session_transaction() as session:
            self.assertEqual([e['name'] for e in session['analytics_events']],['photo_added'])

    def test_validation_failure_expiry_and_commit_failure_have_no_success_events(self):
        self.login(100)
        token = self.token()
        data = self.payload(token)
        data['rows'][1]['quantity']=-2
        self.assertEqual(self.client.post('/add/hinatazaka/batch',json=data).status_code,400)
        self.assertEqual(UserPhoto.query.filter_by(user_id=100,photo_id=1001).one().quantity,2)
        data=self.payload(token)
        with patch('itsdangerous.timed.TimestampSigner.get_timestamp', return_value=9999999999):
            self.assertEqual(self.client.post('/add/hinatazaka/batch',json=data).status_code,409)
        with patch.object(db.session,'commit',side_effect=RuntimeError('fixture failure')):
            self.assertEqual(self.client.post('/add/hinatazaka/batch',json=data).status_code,500)
        self.assertEqual(UserPhoto.query.filter_by(user_id=100,photo_id=1001).one().quantity,2)
        self.assertEqual(PhotoSaveReceipt.query.count(),0)
        with self.client.session_transaction() as session:
            self.assertFalse(session.get('analytics_events'))

    def test_first_photo_marker_survives_collection_deletion_and_csrf(self):
        UserPhoto.query.filter_by(user_id=300).delete(); db.session.commit()
        self.login(300)
        token=self.token()
        self.client.post('/add/hinatazaka/batch',json=self.payload(token))
        with self.client.session_transaction() as session:
            self.assertEqual([e['name'] for e in session.pop('analytics_events')],['photo_added','first_photo_added'])
        UserPhoto.query.filter_by(user_id=300).delete(); db.session.commit()
        token=self.token()
        self.client.post('/add/hinatazaka/batch',json=self.payload(token))
        with self.client.session_transaction() as session:
            self.assertEqual([e['name'] for e in session['analytics_events']],['photo_added'])
        self.app.config['WTF_CSRF_ENABLED']=True
        self.assertEqual(self.client.post('/add/hinatazaka/batch',json=self.payload(token)).status_code,400)

    def test_single_save_and_wishlist_tokens_reject_account_switch(self):
        self.login(100)
        token = self.token()
        wish_token = self.token('/want/hinatazaka/add')
        data=dict(member='メンバーA',costume='2026年 春の制服',photo_type='ヨリ',quantity=2,operation_token=token)
        self.client.post('/add/hinatazaka',data=data)
        self.client.post('/add/hinatazaka',data=data)
        self.assertEqual(UserPhoto.query.filter_by(user_id=100,photo_id=1001).one().quantity,4)
        self.login(200)
        data['operation_token']=wish_token
        self.assertEqual(self.client.post('/want/hinatazaka/add',data=data).status_code,409)

    def test_safe_return_path_and_dev_analytics(self):
        for value in ('https://evil.invalid','//evil.invalid','/\\evil.invalid','/%2f%2fevil.invalid','/login','/auth/continue','/add/x%0aLocation:x','http://['):
            self.assertIsNone(safe_next(value), value)
        self.assertEqual(safe_next('/add/hinatazaka?member=A'),'/add/hinatazaka?member=A')
        self.assertNotIn('googletagmanager.com/gtag/js', self.client.get('/').get_data(as_text=True))

    def test_failed_auth_preserves_continuation_without_logging_success(self):
        self.client.get('/login?next=/add/hinatazaka')
        with patch('routes.auth.firebase_auth.verify_id_token',side_effect=ValueError('fixture-invalid-token')):
            self.assertEqual(self.client.post('/api/me',headers={'Authorization':'Bearer invalid'}).status_code,401)
        with self.client.session_transaction() as session:
            self.assertEqual(session['auth_next'],'/add/hinatazaka')
            self.assertFalse(session.get('analytics_events'))

    def test_group_picker_and_page_group_override_account_default(self):
        html=self.client.get('/').get_data(as_text=True)
        for key in ('nogizaka','sakurazaka','hinatazaka'):
            self.assertIn(f'data-lp-group="{key}"',html)
            self.assertIn(f'href="/add/{key}"',html)
        self.assertEqual(html.count('data-bs-target="#start-groups"'),2)
        self.login(100)
        from models import User
        user=db.session.get(User,100);user.primary_group='nogizaka';db.session.commit()
        for path in ('/add/hinatazaka','/explore/hinatazaka','/index/hinatazaka'):
            html=self.client.get(path).get_data(as_text=True)
            self.assertRegex(html,r'<body[^>]*data-group="hinatazaka"')
        from models import WantShare
        share=WantShare.get_or_create(user.id,'hinatazaka');share.is_public=False;db.session.commit()
        html=self.client.get('/share/hinatazaka/'+share.public_uuid).get_data(as_text=True)
        self.assertRegex(html,r'<body[^>]*data-group="hinatazaka"')

    def test_login_success_is_not_recounted_on_session_sync(self):
        headers={'Authorization':'Bearer fixture-existing'}
        with patch('routes.auth.firebase_auth.verify_id_token',return_value=dict(uid='fixture-100',email='private-100@example.invalid')):
            self.assertEqual(self.client.post('/api/me',headers=headers).status_code,200)
            self.assertEqual(self.client.post('/api/me',headers=headers).status_code,200)
        with self.client.session_transaction() as session:
            self.assertEqual([e['name'] for e in session['analytics_events']],['login'])


class ReceiptMigrationTest(unittest.TestCase):
    def test_upgrade_downgrade_preserve_users(self):
        from sqlalchemy import create_engine, text, inspect
        from alembic.migration import MigrationContext
        from alembic.operations import Operations
        path=Path(__file__).resolve().parents[1]/'migrations/versions/e7a4b920c631_photo_save_receipts.py'
        spec=importlib.util.spec_from_file_location('receipt_migration',path)
        module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        engine=create_engine('sqlite://')
        with engine.begin() as connection:
            connection.execute(text('CREATE TABLE users (id INTEGER PRIMARY KEY)'))
            connection.execute(text('INSERT INTO users VALUES (10)'))
            with Operations.context(MigrationContext.configure(connection)):
                module.upgrade()
                self.assertIn('photo_save_receipts',inspect(connection).get_table_names())
                module.downgrade()
            self.assertEqual(connection.execute(text('SELECT id FROM users')).scalar(),10)
        engine.dispose()


if __name__ == '__main__': unittest.main()
