import datetime, hashlib, json, sqlite3, re, tempfile, threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

def agenda(online,filtro,rows,pedida,observada):
    try:
        if any(datetime.date.fromisoformat(d).isoformat()!=d for d in [pedida,observada]) or pedida!=observada:
            return 'indeterminado'
    except (TypeError,ValueError):return 'indeterminado'
    # Unknown input invalidates the entire observation, including partial counts.
    if type(rows) is not list or any(
            type(state) is not str or state not in ("agendado", "chegou") for state in rows):
        return "indeterminado"
    return anterior(online,filtro,rows)

def anterior(online,filtro,rows):
    if not online or not filtro or not isinstance(rows,list):return 'indeterminado'
    return rows.count('chegou')

def sync(vault,a,b,fresh,x,y):
    if vault!='primary' or not a or not b or not fresh:return 'bloquear'
    return 'sincronizado' if hashlib.sha256(a.encode()).digest()==hashlib.sha256(b.encode()).digest() and x==y else 'conflito'

def conflito():
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'arquivo.txt'
        p.write_bytes('edição B'.encode())
        try:
            with p.open('x') as f:f.write('edição A')
            return 'sobrescrito'
        except FileExistsError:
            q=p.with_suffix('.proposta')
            q.write_bytes('edição A'.encode())
            return [p.read_text('utf8'),q.read_text('utf8'),'conflito']

def citar(docs,cite):
    current=[(k,v) for k,version,v in docs if version==2]
    if len({v for k,v in current})!=1 or cite not in dict(current):return 'abster'
    return f'{dict(current)[cite]} [{cite}]'

def write_event(db, channel, fail=False, unsafe=False):
    """One event transaction. The caller commits or rolls back the connection."""
    db.execute('BEGIN IMMEDIATE')
    row=db.execute('INSERT INTO fila VALUES (?,?) ON CONFLICT DO NOTHING',(channel,'demo-1'))
    if row.rowcount==0 and not unsafe:return 0
    db.execute('INSERT INTO efeitos VALUES (?,?)',(channel,'demo-1'))
    if fail:raise RuntimeError('simulado')
    return 1


def eventos(mode):
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'demo.sqlite'
        def sql(fn):
            db=sqlite3.connect(path,timeout=10)
            try:
                with db:return fn(db)
            finally:db.close()
        sql(lambda db:db.execute('CREATE TABLE fila(canal TEXT, evento TEXT, PRIMARY KEY(canal,evento))'))
        sql(lambda db:db.execute('CREATE TABLE efeitos(canal TEXT, evento TEXT)'))
        def count():return sql(lambda db:db.execute('SELECT count(*) FROM efeitos').fetchone()[0])
        def write(channel='channel-a',fail=False,unsafe=False):
            return sql(lambda db: write_event(db, channel, fail, unsafe))
        if mode=='retry':
            try:write(fail=True)
            except RuntimeError as exc:
                if str(exc)!='simulado':raise
            return [count(),write()+write(),count()]
        if mode=='duplicar':
            write();write(unsafe=True)
            duplicate=sql(lambda db:db.execute('SELECT COUNT(*) FROM efeitos GROUP BY canal, evento HAVING COUNT(*)>1').fetchone())
            return 'duplicata detectada' if duplicate==(2,) else 'falha'
        barrier=threading.Barrier(8,timeout=15)
        def concurrent(_):
            barrier.wait()
            return write()
        with ThreadPoolExecutor(8) as pool:accepted=sum(pool.map(concurrent,range(8)))
        replay=write()
        write('channel-b')
        return [accepted,replay,count()]

def login(ready,state,destination):
    if not ready:return ['pausar',0]
    return ['verificado' if state=='ok' and destination else 'pausar',1]

def trajeto(events):
    paused=quota=verified=False
    checkpoint=0
    for event in events:
        if event=='cota':quota=paused=True
        if paused:
            if event=='retomar' and checkpoint and not quota:paused=False
            continue
        if event=='salvar':checkpoint=1
        if event=='interromper':paused=True;verified=False
        if event=='verificar':verified=True
    return ['pausa' if paused else 'feito' if verified else 'pendente',checkpoint]

def estudo(data,recovery,controls,signal):
    if not(data and recovery and controls):return 'indeterminado'
    return 'revisar' if signal else 'negativo'

def id64(x):
    return json.loads(json.dumps(x)) if isinstance(x,str) and re.fullmatch('[0-9]{1,19}',x) and int(x)<2**63 else 'inválido'

def boletim(day,source,filter_ok):return 'pronto' if day and source and filter_ok else 'pausar'

def continuity(canonical, view, source_revision, view_revision):
    """Compare a status-only projection with its source; reject invalid evidence."""
    if any(type(n) is not int or n < 0 for n in (source_revision, view_revision)):
        return "invalid"
    if type(canonical) is not list or type(view) is not list:
        return "invalid"
    if source_revision != view_revision:
        return "stale"
    def index(rows, source):
        result = {}
        for row in rows:
            required = {"id", "status", "proof"} if source else {"id", "status"}
            if type(row) is not dict or set(row) != required:
                raise ValueError("invalid schema")
            if type(row["id"]) is not str or not row["id"].strip() or row["id"] in result:
                raise ValueError("invalid schema or duplicate")
            if row["status"] not in ("open", "blocked", "done"):
                raise ValueError("invalid status")
            if source and type(row["proof"]) is not bool:
                raise ValueError("proof must be boolean")
            if source and row["status"] == "done" and not row["proof"]:
                raise ValueError("unverified completion")
            result[row["id"]] = row["status"]
        return result
    try:
        return "matched" if index(canonical, True) == index(view, False) else "conflict"
    except (ValueError, TypeError, KeyError):
        return "invalid"

RULES = {f.__name__: f for f in (agenda, sync, conflito, citar, eventos,
    login, trajeto, estudo, id64, boletim, continuity)}
