"""Consistent MySQL backup and empty-target restore. Backups contain private user data."""
import argparse,base64,hashlib,json
from contextlib import closing
from datetime import datetime
from pathlib import Path
import database
from migrate_to_mysql import TABLES

def canonical(data):return json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def encode(v):return {'__bytes__':base64.b64encode(v).decode()} if isinstance(v,bytes) else v
def decode(v):return base64.b64decode(v['__bytes__']) if isinstance(v,dict) and '__bytes__' in v else v

def backup(path):
    with closing(database.connect(None)) as db:
        db.execute('BEGIN IMMEDIATE')
        with db:
            data={t:[{k:encode(v) for k,v in r.items()} for r in db.execute('SELECT * FROM `'+t+'`')] for t in TABLES}
    payload={'version':1,'created_at':datetime.now().isoformat(),'database':database.settings()['database'],'tables':data}
    payload['sha256']=hashlib.sha256(canonical(data).encode()).hexdigest()
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf-8') as f:json.dump(payload,f,ensure_ascii=False)
    return {t:len(rows) for t,rows in data.items()}

def restore(path):
    payload=json.loads(path.read_text(encoding='utf-8'));data=payload['tables']
    if set(data)!=set(TABLES) or payload.get('version')!=1 or hashlib.sha256(canonical(data).encode()).hexdigest()!=payload['sha256']:raise ValueError('Invalid backup or checksum')
    with closing(database.connect(None)) as db:
        db.executescript((database.ROOT/'schema_mysql.sql').read_text(encoding='utf-8'));db.commit()
        db.execute('BEGIN IMMEDIATE')
        with db:
            if any(db.execute('SELECT COUNT(*) FROM `'+t+'`').fetchone()[0] for t in TABLES):raise ValueError('Restore requires an empty target database; existing data unchanged')
            for t in TABLES:
                allowed=database.columns(db,t)
                for row in data[t]:
                    if not set(row).issubset(allowed):raise ValueError('Unexpected backup columns')
                    db.execute('INSERT INTO `'+t+'` ('+','.join('`'+k+'`' for k in row)+') VALUES ('+','.join('?' for _ in row)+')',tuple(decode(v) for v in row.values()))
                restored=[{k:encode(v) for k,v in r.items()} for r in db.execute('SELECT * FROM `'+t+'`')]
                if sorted(map(canonical,restored))!=sorted(map(canonical,data[t])):raise ValueError(t+' restored data differs')
    return {t:len(rows) for t,rows in data.items()}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['backup','restore']);p.add_argument('--file',required=True,type=Path);a=p.parse_args()
    if database.backend()!='mysql':raise SystemExit('This tool requires MySQL')
    print(a.action, (backup if a.action=='backup' else restore)(a.file))
