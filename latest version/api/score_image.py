from flask import Blueprint, request, send_file

from core.error import ArcError, NoData
from core.score_image import generate_score_image
from core.sql import Connect
from core.user import User

from .api_auth import api_try, role_required
from .api_code import success_return

bp = Blueprint('score_image', __name__, url_prefix='/score-image')


def _resolve_user_id(user_id=None, name=None, user_code=None):
    with Connect() as c:
        if user_id:
            return int(user_id)
        if name:
            c.execute('SELECT user_id FROM user WHERE name=?', (name,))
            row = c.fetchone()
            if row:
                return row[0]
        if user_code:
            c.execute('SELECT user_id FROM user WHERE user_code=?', (user_code,))
            row = c.fetchone()
            if row:
                return row[0]
    raise NoData('User not found.', api_error_code=-3)


@bp.route('/list', methods=['GET'])
@role_required(request, ['select', 'select_me'])
@api_try
def score_image_list(user):
    user_id = request.args.get('user_id')
    name = request.args.get('name')
    user_code = request.args.get('user_code')

    if not user_id and not name and not user_code:
        user_id = user.user_id

    target_id = _resolve_user_id(user_id, name, user_code)

    return success_return({
        'user_id': target_id,
        'images': [
            {'mode': 'b30', 'title': 'Player Bests', 'entry_count': 30,
             'url': f'/api/v1/score-image/b30.png?user_id={target_id}'},
            {'mode': 'r10', 'title': 'Player Recents', 'entry_count': 10,
             'url': f'/api/v1/score-image/r10.png?user_id={target_id}'},
        ]
    })


@bp.route('/<string:mode>.png', methods=['GET'])
@role_required(request, ['select', 'select_me'])
@api_try
def score_image_png(user, mode):
    if mode not in ('b30', 'r10'):
        raise ArcError(f'Unsupported mode: {mode}', api_error_code=-1, status=400)

    user_id = request.args.get('user_id')
    name = request.args.get('name')
    user_code = request.args.get('user_code')

    if not user_id and not name and not user_code:
        user_id = user.user_id

    target_id = _resolve_user_id(user_id, name, user_code)
    buf = generate_score_image(target_id, mode)

    return send_file(buf, mimetype='image/png')
