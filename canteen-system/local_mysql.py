"""Start an isolated local MySQL instance; never alter the existing Windows service."""
import argparse,json,secrets,shutil,subprocess,time
from pathlib import Path
import pymysql
ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data/mysql';ADMIN=ROOT/'data/mysql-admin.json'
def start():
    exe=shutil.which('mysqld')
    if not exe:raise SystemExit('MySQL 8.0 is required; add its bin directory to PATH')
    base=Path(exe).parents[1]
    fresh=not (DATA/'mysql').exists()
    flags=getattr(subprocess,'CREATE_NO_WINDOW',0)
    if fresh:
        DATA.mkdir(parents=True,exist_ok=True)
        subprocess.run([exe,'--no-defaults','--initialize-insecure','--basedir='+str(base),'--datadir='+str(DATA)],check=True,creationflags=flags)
    config=json.loads(ADMIN.read_text(encoding='utf-8')) if ADMIN.exists() else dict(host='127.0.0.1',port=3307,user='root',password='')
    if not fresh and not ADMIN.exists():raise SystemExit('Existing project data found but local admin configuration is missing; refusing password reset')
    try:
        db=pymysql.connect(**config,connect_timeout=2,autocommit=True)
    except pymysql.err.OperationalError as error:
        if error.args[0] not in (2003,2006):raise
        subprocess.Popen([exe,'--no-defaults','--basedir='+str(base),'--datadir='+str(DATA),'--port=3307','--bind-address=127.0.0.1','--mysqlx=OFF','--log-error='+str(DATA/'server.err')],creationflags=flags,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(60):
            try:db=pymysql.connect(**config,connect_timeout=1,autocommit=True);break
            except pymysql.err.OperationalError:time.sleep(.25)
        else:raise SystemExit('MySQL did not start; see data/mysql/server.err')
    with db:
        with db.cursor() as c:
            c.execute('SELECT @@datadir');actual=Path(c.fetchone()[0]).resolve()
            if actual!=DATA.resolve():raise SystemExit('Port 3307 is used by a different MySQL instance')
            if fresh:
                config['password']=secrets.token_urlsafe(32)
                c.execute('ALTER USER CURRENT_USER() IDENTIFIED BY %s',(config['password'],))
                ADMIN.write_text(json.dumps(config),encoding='utf-8')
                password=secrets.token_urlsafe(32)
                c.execute('CREATE DATABASE canteen CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin')
                c.execute("CREATE USER 'canteen_app'@'127.0.0.1' IDENTIFIED BY %s",(password,))
                c.execute("GRANT SELECT,INSERT,UPDATE,DELETE,CREATE,ALTER,INDEX,REFERENCES ON canteen.* TO 'canteen_app'@'127.0.0.1'")
                env=ROOT/'.env'
                if not env.exists():env.write_text('DB_BACKEND=mysql\nMYSQL_HOST=127.0.0.1\nMYSQL_PORT=3307\nMYSQL_USER=canteen_app\nMYSQL_PASSWORD='+password+'\nMYSQL_DATABASE=canteen\n',encoding='utf-8')
    print('Project MySQL ready on 127.0.0.1:3307; local credentials are not printed.')
if __name__=='__main__':start()
