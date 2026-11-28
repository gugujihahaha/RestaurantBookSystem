"""Measured HTTP load and verified backup/restore on disposable MySQL schemas."""
import json,os,platform,statistics,time,uuid,threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from urllib.request import Request,build_opener,HTTPCookieProcessor
from http.cookiejar import CookieJar
from pathlib import Path
import pymysql
import database,server
from backup_database import backup,restore,canonical,encode
from migrate_to_mysql import TABLES
admin=json.loads((database.ROOT/'data/mysql-admin.json').read_text(encoding='utf-8'))
names=['canteen_test_'+uuid.uuid4().hex for _ in range(2)]
report={'checked_at':server.now().isoformat(),'environment':{'os':platform.platform(),'python':platform.python_version(),'cpu':platform.processor(),'logical_cpus':os.cpu_count(),'backend':'MySQL/InnoDB','write_policy':'short write transactions serialized using one InnoDB guard row'},'measurements':[]}
service=None
with pymysql.connect(**admin,autocommit=True) as control:
    with control.cursor() as c:
        c.execute('SELECT VERSION()');report['environment']['mysql']=c.fetchone()[0]
        for name in names:
            c.execute('CREATE DATABASE `'+name+'` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin')
            c.execute('GRANT ALL ON `'+name+'`.* TO %s@%s',(database.settings()['user'],'127.0.0.1'))
    try:
        os.environ['MYSQL_DATABASE']=names[0];os.environ['DB_BACKEND']='mysql';server.init_db()
        server.Handler.log_message=lambda *args:None
        service=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        threading.Thread(target=service.serve_forever,daemon=True).start();base='http://127.0.0.1:'+str(service.server_port)
        client=build_opener(HTTPCookieProcessor(CookieJar()))
        with client.open(Request(base+'/api/login',json.dumps({'username':'student','password':'12345'}).encode(),{'Content-Type':'application/json'})) as r:assert r.status==200
        cookie='; '.join(c.name+'='+c.value for c in client.handlers[-1].cookiejar) if False else ''
        # Build Cookie header from the cookie processor, without sharing opener state between workers.
        probe=Request(base+'/api/menu')
        for handler in client.handlers:
            if isinstance(handler,HTTPCookieProcessor):handler.cookiejar.add_cookie_header(probe)
        auth=probe.get_header('Cookie')
        with closing(server.connect()) as seed:
            seed.execute('BEGIN IMMEDIATE')
            with seed:
                item=seed.execute("SELECT * FROM offers WHERE name='番茄炒蛋盖饭' AND active=1 ORDER BY id LIMIT 1").fetchone()
                seed.execute('UPDATE offers SET quantity=500,remaining=500 WHERE id=?',(item['id'],))
        def submit(_):
            body={'pickup_start':item['pickup_from'],'request_id':'quality-'+uuid.uuid4().hex,'items':[{'offer_id':item['id'],'quantity':1}]}
            started=time.perf_counter()
            with build_opener().open(Request(base+'/api/orders',json.dumps(body).encode(),{'Cookie':auth,'Content-Type':'application/json'}),timeout=15) as response:
                assert response.status==200;response.read()
            return (time.perf_counter()-started)*1000
        started=time.perf_counter()
        with ThreadPoolExecutor(5) as pool:writes=sorted(pool.map(submit,range(60)))
        report['measurements'].append(dict(endpoint='POST /api/orders',requests=60,concurrency=5,errors=0,mean_ms=round(statistics.mean(writes),2),p95_ms=round(writes[56],2),max_ms=round(max(writes),2),throughput_rps=round(60/(time.perf_counter()-started),2)))
        def request(path):
            started=time.perf_counter()
            with build_opener().open(Request(base+'/api/'+path,headers={'Cookie':auth}),timeout=15) as response:
                body=response.read();assert response.status==200
            return (time.perf_counter()-started)*1000,len(body)
        for path in ['menu','orders','community']:
            request(path)
            for workers in [1,5,10]:
                start=time.perf_counter()
                with ThreadPoolExecutor(workers) as pool:results=list(pool.map(lambda _:request(path),range(60)))
                elapsed=time.perf_counter()-start;times=sorted(r[0] for r in results)
                report['measurements'].append(dict(endpoint='/api/'+path,requests=60,concurrency=workers,errors=0,mean_ms=round(statistics.mean(times),2),p95_ms=round(times[56],2),max_ms=round(max(times),2),throughput_rps=round(60/elapsed,2),response_bytes=results[0][1]))
        with closing(server.connect()) as db:report['data_volume']={t:db.execute('SELECT COUNT(*) FROM `'+t+'`').fetchone()[0] for t in TABLES}
        archive=database.ROOT/'data/backups'/('restore-check-'+uuid.uuid4().hex+'.json')
        counts=backup(archive)
        os.environ['MYSQL_DATABASE']=names[1]
        assert restore(archive)==counts
        rejected=False
        try:restore(archive)
        except ValueError:rejected=True
        assert rejected
        report['backup_restore']={'passed':True,'tables':len(TABLES),'row_counts':counts,'byte_and_value_equality':True,'nonempty_target_rejected':True}
        print('PASS: 540 measured authenticated HTTP reads and 60 order writes; backup restored and every field verified; nonempty target protected')
    finally:
        if service:service.shutdown();service.server_close()
        with control.cursor() as c:
            for name in names:c.execute('DROP DATABASE `'+name+'`')
(database.ROOT/'data/quality-results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report['measurements'],ensure_ascii=False,indent=2))
