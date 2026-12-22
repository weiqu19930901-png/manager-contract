import io, json, sqlite3, secrets, os, zipfile, re, decimal
from pathlib import Path
from flask import Flask, request, session, g, send_file, abort, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from openpyxl import Workbook, load_workbook
from model import fields, price, samples, date

app = Flask(__name__)
root = Path(os.getenv("CRM_DIR", app.instance_path))
root.mkdir(exist_ok=True, parents=True)
key = root / "secret"
if not key.exists():
    key.write_bytes(secrets.token_bytes(32))
app.config.update(
    SECRET_KEY=key.read_bytes(),
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=9 * 1024**2,
    SESSION_COOKIE_SECURE=os.getenv("HTTPS_ONLY") == "1",
)
path = root / "trade.db"
with sqlite3.connect(path) as conn:
    conn.executescript("""
    create table if not exists demos(space text primary key, last_seen text);
    create table if not exists users(name text primary key,password text,role text,version integer default 1);
    create table if not exists records(id integer primary key,space text,kind text,data text,created text,deleted integer default 0,rev integer default 1,attachment blob);
    create index if not exists workspace on records(space,deleted);
    """)
conn.close()


@app.cli.command("admin")
def admin():
    from getpass import getpass

    pw = getpass("管理员密码 (至少10位): ")
    if len(pw) < 10 or pw != getpass("再次输入: "):
        raise SystemExit("密码过短或不一致")
    with sqlite3.connect(path) as c:
        c.execute(
            "insert into users values('admin',?,'管理员',1) on conflict(name) do update set password=excluded.password,version=version+1",
            (generate_password_hash(pw),),
        )


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.before_request
def setup():
    if request.method == "POST" and request.headers.get("X-CRM") != "1":
        abort(403)
    if not request.path.startswith("/api/"):
        return
    g.db = sqlite3.connect(path)
    g.db.row_factory = sqlite3.Row
    g.space = session.get("space")
    g.role = "演示"
    if g.space != "team" and os.getenv("DEMO", "1") != "1":
        session.clear()
        g.space = None
    if g.space == "team":
        u = g.db.execute(
            "select * from users where name=?", (session.get("name"),)
        ).fetchone()
        if not u or u["version"] != session.get("v"):
            session.clear()
            g.space = None
        else:
            g.role = u["role"]
    if request.endpoint in ("login", "state", "logout"):
        return
    if not g.space:
        abort(401)
    if (
        request.method == "POST"
        and g.role == "只读"
        and request.endpoint not in ("password", "preview")
    ):
        abort(403)


@app.after_request
def secure(r):
    r.headers.update(
        {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Cache-Control": "no-store",
        }
    )
    return r


@app.teardown_request
def close(e):
    if "db" in g:
        g.db.close()


@app.errorhandler(ValueError)
@app.errorhandler(decimal.DecimalException)
def invalid(e):
    return jsonify(error=str(e) if isinstance(e, ValueError) else "数值超出范围"), 400


@app.post("/api/login")
def login():
    d = request.json
    u = g.db.execute("select * from users where name=?", (d["name"],)).fetchone()
    if not u or not check_password_hash(u["password"], d["password"]):
        raise ValueError("账号或密码错误")
    session.clear()
    session.update(name=u["name"], space="team", v=u["version"])
    return {}


@app.post("/api/logout")
def logout():
    session.clear()
    return {}


@app.post("/api/password")
def password():
    d = request.json
    if g.role == "演示":
        abort(403)
    if len(d["password"]) < 10:
        raise ValueError("密码至少10位")
    with g.db:
        if "role" in d:
            if g.role != "管理员" or d["role"] not in ["编辑", "只读"]:
                abort(403)
            try:
                g.db.execute(
                    "insert into users(name,password,role) values(?,?,?)",
                    (d["name"], generate_password_hash(d["password"]), d["role"]),
                )
            except sqlite3.IntegrityError:
                raise ValueError("用户名已存在")
        else:
            u = g.db.execute(
                "select * from users where name=?", (session["name"],)
            ).fetchone()
            if not check_password_hash(u["password"], d["old"]):
                raise ValueError("原密码错误")
            g.db.execute(
                "update users set password=?,version=version+1 where name=?",
                (generate_password_hash(d["password"]), session["name"]),
            )
            session.clear()
    return {}


def fetch(i):
    row = g.db.execute(
        "select id,kind,data,deleted,rev from records where space=? and id=?",
        (g.space, i),
    ).fetchone()
    if not row:
        raise ValueError("关联记录不存在")
    return row


def validate(k, d, i=0, restore=False):
    if k not in fields:
        abort(400)
    out = {}
    for name, f in fields[k].items():
        if f["auto"]:
            continue
        v = str(d.get(name, "")).strip()
        if not v and f["opts"]:
            v = f["opts"][0]
        if not v and f["required"]:
            raise ValueError("请填写" + name)
        if not v:
            continue
        if len(v) > 3000:
            raise ValueError(name + "过长")
        if name.endswith("日"):
            from datetime import datetime

            datetime.strptime(v, "%Y-%m-%d")
        if f["opts"] and v not in f["opts"]:
            raise ValueError(name + "选项错误")
        if f["number"]:
            if (
                not re.fullmatch(r"\d{1,12}(\.\d{1,6})?", v)
                or (name in ("数量", "起订量", "汇率") and not float(v))
                or (name == "评分" and float(v) > 100)
            ):
                raise ValueError(name + "数值错误")
        if f["ref"]:
            row = fetch(int(v))
            if row["deleted"] or row["kind"] not in f["ref"].split(","):
                raise ValueError("关联类型错误或已删除")
            linked = json.loads(row["data"])
            if name in ("供货价", "询价") and linked["产品"] != out["产品"]:
                raise ValueError("关联产品不一致")
            if k == "报价" and name == "询价" and linked["客户"] != out["客户"]:
                raise ValueError("客户不一致")
            if k == "报价" and name == "客户":
                out["买方"] = linked["公司"]
            if k == "报价" and name == "产品":
                out["商品"] = linked.get("英文名") or linked["品名"]
        out[name] = v
    if k in ("供应商", "客户", "产品"):
        for r in g.db.execute(
            "select data from records where kind=? and space=? and deleted=0 and id!=?",
            (k, g.space, i),
        ):
            other = json.loads(r[0])
            for n in ("公司", "型号", "邮箱", "电话"):
                if out.get(n) and out[n].casefold() == other.get(n, "").casefold():
                    raise ValueError(n + "重复：" + out[n])
    if k == "报价":
        out.update(price(out))
    return json.dumps(out, ensure_ascii=False)


def add(k, d, t=0, blob=None):
    data = validate(k, d)
    return g.db.execute(
        "insert into records(space,kind,data,created,attachment) values(?,?,?,?,?)",
        (g.space, k, data, date(t), blob),
    ).lastrowid


@app.get("/api/state")
def state():
    demo = os.getenv("DEMO", "1") == "1"
    if g.role == "演示":
        if not demo:
            return dict(locked=True)
        with g.db:
            g.db.execute("begin immediate")
            cutoff = date(-7)
            g.db.execute(
                "delete from records where space in (select space from demos where last_seen<?)",
                (cutoff,),
            )
            g.db.execute("delete from demos where last_seen<?", (cutoff,))
            if not g.db.execute(
                "update demos set last_seen=? where space=?", (date(), g.space)
            ).rowcount:
                session["space"] = g.space = secrets.token_hex(18)
                g.db.execute("insert into demos values (?,?)", (g.space, date()))
                samples(add)
    rows = [
        dict(r) | {"data": json.loads(r["data"])}
        for r in g.db.execute(
            "select id,kind,data,created,deleted,rev from records where space=? order by id desc",
            (g.space,),
        )
    ]
    return dict(
        rows=rows,
        fields=fields,
        role=g.role,
        user=session.get("name", "演示用户"),
        today=date(),
    )


@app.post("/api/save")
def save():
    d = request.json
    k = d["kind"]
    with g.db:
        g.db.execute("begin immediate")
        if not d.get("id"):
            if k == "文件":
                abort(400)
            return dict(id=add(k, d["data"]))
        i = int(d["id"])
        r = fetch(i)
        if r["kind"] != k or r["rev"] != d["rev"]:
            raise ValueError("记录已变化，请刷新")
        deleted = int(bool(d.get("deleted")))
        data = r["data"]
        if deleted:
            for other in g.db.execute(
                "select kind,data from records where space=? and deleted=0", (g.space,)
            ):
                obj = json.loads(other["data"])
                if any(
                    f["ref"] and obj.get(n) == str(i)
                    for n, f in fields[other["kind"]].items()
                ):
                    raise ValueError("请先处理关联的" + other["kind"])
        elif r["deleted"]:
            validate(k, json.loads(data), i)
        elif k != "文件":
            if k == "报价":
                raise ValueError("请复制为新版")
            data = validate(k, d["data"], i)
        g.db.execute(
            "update records set data=?,deleted=?,rev=rev+1 where id=?",
            (data, deleted, i),
        )
    return dict(id=i)


@app.post("/api/upload")
def upload():
    f = request.files["file"]
    with g.db:
        g.db.execute("begin immediate")
        return dict(
            id=add("文件", dict(request.form, 文件名=f.filename), blob=f.read())
        )


@app.get("/api/file/<int:i>")
def file(i):
    r = fetch(i)
    if r["kind"] != "文件" or r["deleted"]:
        abort(404)
    b = g.db.execute("select attachment from records where id=?", (i,)).fetchone()[0]
    if request.args.get("image"):
        for prefix, mime in [
            (b"\x89PNG\r\n\x1a\n", "image/png"),
            (b"\xff\xd8\xff", "image/jpeg"),
        ]:
            if b.startswith(prefix):
                return send_file(io.BytesIO(b), mimetype=mime)
        abort(415)
    return send_file(
        io.BytesIO(b),
        download_name=json.loads(r["data"])["文件名"],
        as_attachment=True,
        mimetype="application/octet-stream",
    )


@app.post("/api/price")
def preview():
    return price(request.json)


@app.get("/api/backup")
def backup():
    if g.role != "管理员":
        abort(403)
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "backup.db"
        c = sqlite3.connect(p)
        g.db.backup(c)
        c.execute("delete from records where space!='team'")
        c.execute("delete from demos")
        c.commit()
        c.execute("vacuum")
        c.close()
        return send_file(
            io.BytesIO(p.read_bytes()),
            as_attachment=True,
            download_name="trade-" + date() + ".db",
        )


@app.get("/api/excel/<k>")
def excel(k):
    if k not in fields:
        abort(404)
    w = Workbook()
    s = w.active

    def append(values):
        s.append(values)
        for cell in s[s.max_row]:
            cell.data_type = "s"

    if request.args.get("quote"):
        r = fetch(int(request.args["quote"]))
        if r["kind"] != "报价" or r["deleted"]:
            abort(404)
        d = json.loads(r["data"])
        append(["Quotation", str(r["id"]), d["卖方"]])
        for a, b in zip(
            "买方 商品 数量 条款 币种 单价 总价 有效日".split(),
            "Buyer Product Quantity Terms Currency Price Total Validity".split(),
        ):
            append([b, d.get(a, "")])
    else:
        if g.role == "只读":
            abort(403)
        append(list(fields[k]))
        if not request.args.get("blank"):
            for r in g.db.execute(
                "select data from records where space=? and kind=? and deleted=0",
                (g.space, k),
            ):
                d = json.loads(r[0])
                append([d.get(n, "") for n in fields[k]])
    buf = io.BytesIO()
    w.save(buf)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name=k + ".xlsx")


@app.post("/api/import/<k>")
def import_sheet(k):
    if k not in ("客户", "供应商", "产品"):
        abort(400)
    f = request.files["file"]
    try:
        with zipfile.ZipFile(f) as z:
            if sum(a.file_size for a in z.infolist()) > 30000000:
                abort(413)
        f.seek(0)
        sheet = load_workbook(f, read_only=True).active
        rows = sheet.iter_rows(max_col=len(fields[k]), values_only=True)
        if list(next(rows)) != list(fields[k]):
            raise ValueError()
        data = []
        for n, row in enumerate(rows):
            if n >= 2000:
                abort(413)
            if any(row):
                data.append({a: str(b) for a, b in zip(fields[k], row) if b != None})
    except Exception:
        raise ValueError("请使用系统导出的模板，最多 2000 行")
    with g.db:
        g.db.execute("begin immediate")
        for obj in data:
            add(k, obj)
    return dict(count=len(data))


if __name__ == "__main__":
    app.run(port=8000)
