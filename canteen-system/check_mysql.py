"""Run existing business or browser checks against a disposable MySQL schema."""
import argparse,json,os,re,subprocess,sys,uuid
from pathlib import Path
import pymysql
import database
p=argparse.ArgumentParser();p.add_argument('--browser',action='store_true');a=p.parse_args()
admin=json.loads((database.ROOT/'data/mysql-admin.json').read_text(encoding='utf-8'))
name='canteen_test_'+uuid.uuid4().hex
config=database.settings()
with pymysql.connect(**admin,autocommit=True) as db:
    with db.cursor() as c:
        c.execute('CREATE DATABASE `'+name+'` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin')
        c.execute('GRANT ALL ON `'+name+'`.* TO %s@%s',(config['user'],'127.0.0.1'))
    try:
        env={**os.environ,'DB_BACKEND':'mysql','CHECK_MYSQL_DATABASE':name,'MYSQL_DATABASE':name}
        cmd=['node','check_browser.cjs'] if a.browser else [sys.executable,'check_business.py']
        result=subprocess.run(cmd,cwd=database.ROOT,env=env)
        if result.returncode:raise SystemExit(result.returncode)
    finally:
        with db.cursor() as c:c.execute('DROP DATABASE `'+name+'`')
