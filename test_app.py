import os, unittest, io, tempfile, sqlite3
from unittest.mock import patch
from openpyxl import load_workbook
from werkzeug.security import generate_password_hash

tmp = tempfile.TemporaryDirectory()
os.environ["CRM_DIR"] = tmp.name
os.environ["DEMO"] = "1"
from app import app, path


class Trade(unittest.TestCase):
    def setUp(self):
        app.testing = True
        self.c = app.test_client()
        self.rows = self.c.get("/api/state").json["rows"]

    def one(self, k):
        return next(r for r in self.rows if r["kind"] == k)

    def post(self, url, obj, status=200, file=False):
        r = self.c.post(
            "/api/" + url,
            headers={"X-CRM": "1"},
            **({"data": obj} if file else {"json": obj}),
        )
        self.assertEqual(r.status_code, status, r.data[:180])
        return r.json

    def test_price(self):
        d = dict(
            数量="100",
            采购单价元="10",
            运费元="50",
            汇率="7",
            模式="毛利率",
            比例="25",
            币种="USD",
        )
        self.assertEqual(
            self.post("price", d), dict(单价="2.00", 总价="200.00", 利润元="350.00")
        )
        self.post("price", d | dict(比例="100"), 400)
        product = self.post("save", dict(kind="产品", data=dict(品名="Lamp", 型号="L1")))
        quote = d | dict(客户=str(self.one("客户")["id"]), 产品=str(product["id"]), 卖方="Test")
        self.post("save", dict(kind="报价", data=quote))
        q = next(r for r in self.c.get("/api/state").json["rows"] if r["kind"] == "报价")
        b = self.c.get("/api/excel/报价?quote=" + str(q["id"])).data
        sheet = load_workbook(io.BytesIO(b)).active
        self.assertEqual(sheet["B8"].value, q["data"]["总价"])
        self.assertNotIn("利润", str(list(sheet.values)))

    def test_recycle(self):
        obj = dict(kind="客户", data=dict(公司="Example", 国家="US"))
        i = self.post("save", obj)["id"]
        self.post("save", obj, 400)
        self.post("save", obj | dict(id=i, deleted=1, rev=1))
        self.post("save", obj | dict(id=i, deleted=0, rev=2))
        self.post("save", obj | dict(id=i, deleted=1, rev=1), 400)
        contact = dict(姓名="Test", 单位=str(self.one("客户")["id"]))
        self.post("save", dict(kind="联系人", data=contact))
        self.post("save", self.one("客户") | dict(deleted=1), 400)

    def test_excel(self):
        w = load_workbook(io.BytesIO(self.c.get("/api/excel/客户?blank=1").data))
        w.active.append(["=1+2", "China"])
        b = io.BytesIO()
        w.save(b)
        self.assertEqual(
            self.post(
                "import/客户", {"file": (io.BytesIO(b.getvalue()), "a.xlsx")}, file=True
            )["count"],
            1,
        )
        self.post(
            "import/客户", {"file": (io.BytesIO(b.getvalue()), "a.xlsx")}, 400, True
        )
        sheet = load_workbook(io.BytesIO(self.c.get("/api/excel/客户").data)).active
        self.assertTrue(all(c.data_type != "f" for c in sheet["A"]))

    def test_file_isolation(self):
        i = self.post(
            "upload",
            dict(关联=str(self.one("客户")["id"]), file=(io.BytesIO(b"abc"), "x.txt")),
            file=True,
        )["id"]
        url = "/api/file/" + str(i)
        self.assertEqual(self.c.get(url).data, b"abc")
        self.assertEqual(app.test_client().get(url).status_code, 401)
        self.assertEqual(self.c.get("/api/backup").status_code, 403)

    def test_team(self):
        pw = "temporary-test-only"
        with sqlite3.connect(path) as c:
            c.execute(
                "insert into users values ('admin',?,'管理员',1)",
                (generate_password_hash(pw),),
            )
        with patch.dict(os.environ, DEMO="0"):
            self.assertTrue(self.c.get("/api/state").json["locked"])
            self.post("login", dict(name="admin", password=pw))
            self.assertFalse(self.c.get("/api/state").json["rows"])
            self.post("password", dict(name="reader", password=pw, role="只读"))
            b = self.c.get("/api/backup").data
            db = sqlite3.connect(":memory:")
            db.deserialize(b)
            self.assertEqual(db.execute("pragma integrity_check").fetchone()[0], "ok")
            self.assertFalse(db.execute("select * from records").fetchall())
            db.close()
            self.post("login", dict(name="reader", password=pw))
            self.post("save", {}, 403)
            self.post("password", dict(old=pw, password=pw + "2"))
            self.assertTrue(self.c.get("/api/state").json["locked"])

    def test_demo_history(self):
        self.assertEqual([r["kind"] for r in self.rows], ["客户"])
        other = app.test_client().get("/api/state").json["rows"]
        self.assertNotEqual(self.rows[0]["id"], other[0]["id"])
        self.assertEqual(self.rows, self.c.get("/api/state").json["rows"])
