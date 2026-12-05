from flask import Blueprint, render_template, request, redirect, url_for, jsonify, current_app
from firebase_admin import auth as firebase_auth
from models import User
from extensions import db, csrf
from sqlalchemy.exc import IntegrityError
from uuid import uuid4
import re
import os
import base64
from flask_login import login_user, current_user
from flask import session
from services.guest_flow import remember_next, continuation
from services.analytics import queue_event


auth_bp = Blueprint('auth', __name__)


class _AdminIdentityMismatch(Exception):
    """A different Firebase identity must never take over user ID 1."""


def _find_login_user(uid, email):
    user = User.query.filter_by(firebase_uid=uid).first()
    if not user and email:
        user = User.query.filter_by(email=email).first()
    if user is not None and user.id == 1 and user.firebase_uid != uid:
        raise _AdminIdentityMismatch
    return user


def get_current_user():
    auth_header = request.headers.get('Authorization', '')

    if not auth_header.startswith("Bearer "):
        return None

    token = auth_header.split(" ", 1)[1].strip()

    try:
        decoded = firebase_auth.verify_id_token(token)
        uid = decoded['uid']
        return User.query.filter_by(firebase_uid=uid).first()
    except Exception:
        return None

@auth_bp.route('/login')
def login():
    remember_next()
    if current_user.is_authenticated:
        return redirect(continuation())
    return render_template('login.html')


@auth_bp.route('/register')
def register():
    remember_next()
    return render_template('register.html')


@auth_bp.route('/first-register')
def first_register():
    return render_template('first-register.html')

@auth_bp.route('/')
def home():
    if not current_user.is_authenticated:
        return render_template('lp.html')

    if not current_user.username:
        return redirect(url_for('auth.first_register'))

    return redirect(url_for('photo.index', group_key=current_user.get_default_group_key()))

@auth_bp.route('/finish-login')
def finish_login():
    remember_next()
    return render_template('finish-login.html')


@auth_bp.route('/auth/continue')
def continue_login():
    if not current_user.is_authenticated:
        return redirect(url_for('auth.login'))
    if not current_user.username:
        return redirect(url_for('auth.first_register'))
    target = continuation()
    if target.startswith(('/add/', '/want/')):
        from urllib.parse import urlsplit
        session['guest_resume_path'] = urlsplit(target).path
    session.pop('auth_next', None)
    return redirect(target)

@auth_bp.route('/api/create-user', methods=['POST'])
@csrf.exempt
def create_user():

    auth_header = request.headers.get('Authorization', '')

    if not auth_header.startswith("Bearer "):
        return jsonify({'error': 'Invalid Authorization header'}), 401

    token = auth_header.split(" ", 1)[1].strip()

    try:
        decoded_token = firebase_auth.verify_id_token(token)

        uid = decoded_token['uid']
        email = decoded_token.get('email')

        if email:
            email = email.lower()

        user = _find_login_user(uid, email)

        if user:
            if user.firebase_uid != uid:
                user.firebase_uid = uid
            if email and user.email != email:
                user.email = email
            db.session.commit()
        else:
            user = User(
                firebase_uid=uid,
                email=email,
                username=None,
                primary_group=None,
            )
            user.set_selected_groups([])

            db.session.add(user)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                user = _find_login_user(uid, email)
                if not user:
                    raise

        return jsonify({'status': 'ok'})

    except _AdminIdentityMismatch:
        db.session.rollback()
        return jsonify({'error': 'unauthorized'}), 401

    except firebase_auth.InvalidIdTokenError:
        return jsonify({'error': 'Invalid token'}), 401

    except firebase_auth.ExpiredIdTokenError:
        return jsonify({'error': 'Token expired'}), 401

    except Exception as e:
        current_app.logger.error(f"create_user error: {e}", exc_info=True)
        return jsonify({'error': 'Server error'}), 500

@auth_bp.route('/api/me', methods=['POST'])
@csrf.exempt
def api_me():
    auth_header = request.headers.get('Authorization', '')
    if not auth_header.startswith("Bearer "):
        return jsonify({'error': 'unauthorized'}), 401

    token = auth_header.split(" ", 1)[1].strip()

    try:
        decoded = firebase_auth.verify_id_token(token)
        uid = decoded['uid']
        email = (decoded.get('email') or '').lower() or None

        user = _find_login_user(uid, email)

        if user:
            if user.firebase_uid != uid:
                user.firebase_uid = uid
            if email and user.email != email:
                user.email = email
            db.session.commit()
        else:
            user = User(
                firebase_uid=uid,
                email=email,
                username=None,
                primary_group=None,
            )
            user.set_selected_groups([])
            db.session.add(user)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                user = _find_login_user(uid, email)
                if not user:
                    raise

    except _AdminIdentityMismatch:
        db.session.rollback()
        return jsonify({'error': 'unauthorized'}), 401
    except firebase_auth.ExpiredIdTokenError:
        return jsonify({'error': 'token_expired'}), 401
    except firebase_auth.InvalidIdTokenError as e:
        current_app.logger.error(f"api_me invalid token: {e}")
        return jsonify({'error': 'invalid_token'}), 401
    except Exception as e:
        current_app.logger.error(f"api_me verify/token error: {e}", exc_info=True)
        return jsonify({'error': 'unauthorized'}), 401

    was_authenticated = current_user.is_authenticated and current_user.id == user.id
    login_user(user, remember=True)
    if not was_authenticated and user.username:
        queue_event('login')

    is_setup_complete = bool(
        user.username
    )

    return jsonify({
        'status': 'ok',
        'is_setup_complete': is_setup_complete,
        'redirect': url_for('auth.continue_login')
    })

@auth_bp.route('/api/setup/username', methods=['POST'])
@csrf.exempt
def setup_username():

    user = get_current_user()
    if not user:
        return jsonify({'error': 'unauthorized'}), 401

    data = request.get_json(silent=True) or {}
    username = data.get('username', '').strip()

    if not username:
        return jsonify({'error': 'ユーザー名を入力してください'}), 400

    if not re.match(r'^[\wぁ-んァ-ヶ一-龥ー\s.-]{1,20}$', username):
        return jsonify({'error': 'ユーザー名の形式が正しくありません'}), 400

    from trade.service import lock_users
    lock_users(user.id)
    is_new_setup = not user.username
    user.username = username
    db.session.commit()
    if is_new_setup:
        queue_event('sign_up')

    return jsonify({'status': 'ok'})

@auth_bp.route('/api/setup/icon', methods=['POST'])
@csrf.exempt
def setup_icon():

    user = get_current_user()
    if not user:
        return jsonify({'error': 'unauthorized'}), 401

    data = request.get_json(silent=True) or {}
    image_data = data.get('image')

    if not image_data:
        return jsonify({'error': '画像データがありません'}), 400

    try:
        header, encoded = image_data.split(",", 1)
        binary = base64.b64decode(encoded)

        filename = f"{uuid4().hex}.png"
        save_path = os.path.join("static", "uploads", filename)

        os.makedirs(os.path.dirname(save_path), exist_ok=True)

        with open(save_path, "wb") as f:
            f.write(binary)

        user.icon_url = f"/static/uploads/{filename}"
        db.session.commit()

        return jsonify({'status': 'ok', 'icon_url': user.icon_url})

    except Exception as e:
        current_app.logger.error(f"icon upload error: {e}", exc_info=True)
        return jsonify({'error': 'アップロード失敗'}), 500
