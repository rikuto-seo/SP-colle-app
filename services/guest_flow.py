"""Guest entry policy and safe, same-origin authentication continuation."""
from functools import wraps
from urllib.parse import urlsplit, unquote
from time import time

from flask import request, session, render_template, url_for
from flask_login import current_user


def safe_next(value):
    if not isinstance(value, str) or len(value) > 2048:
        return None
    decoded = unquote(value)
    if any(ord(c) < 32 for c in decoded) or '\\' in decoded:
        return None
    try:
        parsed = urlsplit(decoded)
    except ValueError:
        return None
    if parsed.scheme or parsed.netloc or not decoded.startswith('/') or decoded.startswith('//'):
        return None
    # Continue only to application pages, never auth callbacks or arbitrary paths.
    if not parsed.path.startswith(('/add/', '/want/', '/explore', '/trade/', '/index/', '/stats/', '/missing/', '/mypage', '/shared/', '/share/', '/give/', '/edit_profile', '/change_password', '/confirm_delete')):
        return None
    return value


def remember_next():
    target = safe_next(request.args.get('next'))
    if target:
        session['auth_next'] = target
        session['auth_next_at'] = time()
    return target


def continuation():
    if time() - session.get('auth_next_at', 0) > 1800:
        session.pop('auth_next', None)
    return safe_next(session.get('auth_next')) or url_for('auth.home')


def personal_page(label):
    """Render an invitation before any personal query; do not invent zero data."""
    def decorate(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not current_user.is_authenticated:
                from models import GROUP_KEYS
                from flask import abort
                key = kwargs.get('group_key')
                if key not in GROUP_KEYS:
                    abort(404)
                return render_template('guest_collection.html', group_key=key, page_label=label)
            return view(*args, **kwargs)
        return wrapped
    return decorate
