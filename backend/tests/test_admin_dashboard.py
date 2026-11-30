from tests.test_deployment import boot


def test_owner_access_and_activity(tmp_path):
    result = boot(tmp_path, """
import os, app, db
from werkzeug.security import generate_password_hash
owner = db.create_user('Owner','owner@example.test','9000000000',generate_password_hash('testing-password'))
other = db.create_user('Other','other@example.test','9000000001',generate_password_hash('testing-password'))
os.environ['ADMIN_USER_ID'] = str(owner['id'])
client = app.app.test_client()
assert client.get('/api/admin/users').status_code == 404
r=client.post('/api/auth/login',json={'email':'other@example.test','password':'testing-password','is_admin':True})
assert r.status_code == 200 and not r.json['user']['is_admin']
assert client.get('/api/admin/users').status_code == 404
client.post('/api/auth/logout')
assert client.post('/api/auth/login',json={'email':'owner@example.test','password':'wrong'}).status_code == 401
assert client.get('/api/admin/users').status_code == 404
r=client.post('/api/auth/login',json={'email':'owner@example.test','password':'testing-password'})
assert r.json['user']['is_admin']
assert client.get('/api/auth/me').json['user']['is_admin']
r=client.get('/api/admin/users')
assert r.status_code == 200 and r.json['total'] == 2
assert 'no-store' in r.headers['Cache-Control']
for u in r.json['users']:
 assert set(u) == {'id','full_name','email','created_at','last_login','last_seen','login_count'}
 assert u['last_login'] and u['last_seen'] and u['login_count'] == 1
assert client.get('/api/admin/users?page=2').json['users'] == []
os.environ.pop('ADMIN_USER_ID')
assert client.get('/api/admin/users').status_code == 404
""")
    assert result.returncode == 0, result.stderr + result.stdout
