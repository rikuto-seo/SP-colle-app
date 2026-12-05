"""Account-bound operation tokens and transactional save receipts."""
import secrets
from flask import current_app, abort
from flask_login import current_user
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from extensions import db
from models import UserPhoto, PhotoSaveReceipt
from services.analytics import queue_event


def serializer():
    return URLSafeTimedSerializer(current_app.secret_key, salt='photo-save-v1')


def operation_token():
    return serializer().dumps({'user': current_user.id, 'key': secrets.token_hex(16)}) if current_user.is_authenticated else ''


def begin_save(token):
    """Caller holds the user-row lock until committing the receipt and data."""
    if not token:  # Legacy integrations retain their original behavior.
        return None, False
    if not isinstance(token, str) or len(token) > 2048:
        abort(400)
    try:
        data = serializer().loads(token, max_age=1800)
    except (BadSignature, SignatureExpired):
        abort(409, description='操作の有効期限が切れました。画面を再読み込みしてください。')
    if data.get('user') != current_user.id:
        abort(409, description='アカウントが切り替わりました。画面を再読み込みしてください。')
    key = data['key']
    return key, db.session.get(PhotoSaveReceipt, (current_user.id, key)) is not None


def record_save(key):
    first_key = 'first-photo'
    marker = db.session.get(PhotoSaveReceipt, (current_user.id, first_key))
    first = marker is None and not UserPhoto.query.filter_by(user_id=current_user.id).first()
    if marker is None:
        db.session.add(PhotoSaveReceipt(user_id=current_user.id, operation_key=first_key))
    if key:
        db.session.add(PhotoSaveReceipt(user_id=current_user.id, operation_key=key))
    return first


def saved_events(first, group, count):
    queue_event('photo_added', group=group, photo_count=count, target_feature='collection')
    if first:
        queue_event('first_photo_added', group=group, photo_count=count, target_feature='collection')
