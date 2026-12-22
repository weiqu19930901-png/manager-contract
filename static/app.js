const $ = (s) => document.querySelector(s),
  modal = $("dialog");
const esc = (x) =>
  String(x ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
const icon = (n) => `<i data-lucide="${n}"></i>`;
const icons = () => lucide.createIcons();
const nav = {
  工作台: "layout-dashboard",
  客户: "users",
  供应商: "factory",
  产品: "package",
  联系人: "contact",
  跟进: "messages-square",
  询价: "clipboard-list",
  供货价: "scale",
  报价: "file-spreadsheet",
  文件: "folder-open",
  回收站: "trash-2",
  设置: "settings",
};
const titles = {
  供货价: "采购比价",
  跟进: "跟进记录",
  联系人: "联系人",
  工作台: "工作台",
  设置: "系统设置",
  回收站: "回收站",
};
const title = (k) => titles[k] || k + "管理";
let S,
  page = "工作台",
  days = 14,
  query = "",
  filter = "",
  dueOnly = false,
  timer;
function toast(t) {
  (modal.open ? modal : document.body).append(
    $("#toast") ||
      Object.assign(document.createElement("div"), { id: "toast" }),
  );
  $("#toast").textContent = t;
  clearTimeout(timer);
  timer = setTimeout(() => ($("#toast").textContent = ""), 3300);
}
async function api(path, data) {
  const r = await fetch(
    "/api/" + path,
    data
      ? {
          method: "POST",
          headers: {
            "X-CRM": "1",
            ...(data instanceof FormData
              ? {}
              : { "Content-Type": "application/json" }),
          },
          body: data instanceof FormData ? data : JSON.stringify(data),
        }
      : {},
  );
  if (!r.ok)
    throw Error(
      (await r.json().catch(() => ({}))).error ||
        { 401: "请重新登录", 403: "没有权限", 413: "文件过大" }[r.status] ||
        "请求失败，请刷新重试",
    );
  return r.json();
}
window.onunhandledrejection = (e) => toast(e.reason.message);
const rows = (k) => S.rows.filter((r) => !r.deleted && (!k || r.kind === k));
const find = (id) => S.rows.find((r) => r.id == id);
function label(r) {
  if (!r) return "—";
  let d = r.data;
  return (
    d.公司 ||
    d.姓名 ||
    d.品名 ||
    d.主题 ||
    d.需求 ||
    d.文件名 ||
    (r.kind == "报价"
      ? "Q" + r.id + " · " + d.买方
      : label(find(d.产品)) + " / " + label(find(d.供应商)) + " ¥" + d.单价元)
  );
}
const show = (r, n) =>
  S.fields[r.kind][n]?.ref ? label(find(r.data[n])) : r.data[n] || "—";
modal.addEventListener("close", () => {
  if ($("#toast")) document.body.append($("#toast"));
});
const can = () => S.role != "只读";
const logo = `<div class="brand"><svg viewBox="0 0 40 40"><rect width="40" height="40" rx="12" fill="#3166f6"/><path d="M6 25L23 6 18 25Z" fill="white"/><path d="M21 25L25 11 33 25Z" fill="#99e4ff"/><path d="M7 28Q19 31 34 27L30 32H12Z" fill="white"/></svg>海拓<span>CRM</span></div>`;
const taskList = () =>
  rows("跟进")
    .filter((r) => r.data.状态 == "待办" && r.data.下次跟进日)
    .sort((a, b) => a.data.下次跟进日.localeCompare(b.data.下次跟进日));
const due = () => taskList().filter((r) => r.data.下次跟进日 <= S.today);
async function load() {
  S = await api("state");
  if (S.locked) {
    $("#app").innerHTML = logo + '<center><button class="primary" onclick="login()">登录正式账号</button></center>';
    login();
    return;
  }
  render();
}
function go(k, only = false) {
  modal.close();
  page = k;
  query = filter = "";
  dueOnly = only;
  render();
  scrollTo(0, 0);
}
function render() {
  $("#app").innerHTML = `<aside>${logo}${Object.keys(nav)
    .map(
      (k, i) =>
        `${{ 0: "概览", 1: "业务管理", 6: "交易管理", 9: "系统工具" }[i] ? `<small>${{ 0: "概览", 1: "业务管理", 6: "交易管理", 9: "系统工具" }[i]}</small>` : ""}<button class="${page === k ? "active" : ""}" onclick="go('${k}')">${icon(nav[k])}${title(k)}${k == "跟进" && due().length ? "<b>" + due().length + "</b>" : ""}</button>`,
    )
    .join("")}
 <button class="login" onclick="${S.role == "演示" ? "login()" : "logout()"}">${icon("log-in")}${S.role == "演示" ? "登录正式账号" : "退出登录"}</button></aside>
 <main><header><button class="mobile" onclick="$('aside').classList.toggle('open')">${icon("menu")}</button><div class="search">${icon("search")}<input id="global" placeholder="搜索客户、供应商、产品…" oninput="searchAll(this.value)"><kbd>⌘ K</kbd><section id="hits" hidden></section></div>
 <button class="bell" aria-label="待办" onclick="go('跟进',true)">${icon("bell")}${due().length ? "<em></em>" : ""}</button>
 <button class="user" onclick="go('设置')"><span class="avatar">${esc(S.user[0])}</span>${esc(S.user)} ${icon("chevron-down")}</button></header>
 <article><div class="head"><h1>${title(page)}</h1>${page == "工作台" ? `<span class="today">${icon("calendar-days")} ${new Date(S.today).toLocaleDateString("zh-CN", { month: "long", day: "numeric", weekday: "long", year: "numeric" })}</span>` : ""}
 <div class="actions">${can() && S.fields[page] ? `<button class="outline" onclick="excel()">${icon("arrow-down-up")}导入导出</button>` : ""}${can() && (page == "工作台" || S.fields[page]) ? `<button class="primary" onclick="${page == "工作台" ? "quick()" : "edit(page)"}">${icon("plus")}${page == "工作台" ? "快速新建" : "新增" + page}</button>` : ""}</div></div>
 <div id="content"></div></article></main>`;
  if (page == "工作台") dashboard();
  else if (page == "设置") settings();
  else list();
  icons();
}
document.addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key == "k" && $("#global")) {
    e.preventDefault();
    $("#global").focus();
  }
});
document.addEventListener("click", (e) => {
  if (!e.target.closest(".search") && $("#hits")) $("#hits").hidden = true;
  if (!e.target.closest("aside,.mobile")) $("aside")?.classList.remove("open");
});
function matches(r, s) {
  return [r.kind, r.id, ...Object.keys(r.data).map((n) => show(r, n))]
    .join(" ")
    .toLowerCase()
    .includes(s.trim().toLowerCase());
}
function searchAll(v) {
  $("#hits").hidden = !v;
  $("#hits").innerHTML =
    rows()
      .filter((r) => matches(r, v))
      .slice(0, 12)
      .map(
        (r) =>
          `<button onclick="detail(${r.id})">${r.kind} · ${esc(label(r))}</button>`,
      )
      .join("") || "未找到相关记录";
}
const day = (n) =>
  new Date(Date.parse(S.today) + 86400000 * n).toISOString().slice(0, 10);
const series = (k, n) =>
  Array.from(
    { length: n },
    (_, i) => rows(k).filter((r) => r.created == day(i - n + 1)).length,
  );
const colors = ["#3467fa", "#10b59a", "#9061ed", "#f2993e"];
function curve(a, color, w, h, max, uid) {
  const pts = a.map((v, i) => [(i * w) / (a.length - 1), h - (h * v) / max]);
  let p = "M" + pts[0];
  for (let i = 1; i < a.length; i++) {
    let [x, y] = pts[i],
      [u, v] = pts[i - 1],
      m = (x + u) / 2;
    p += ` C${m},${v} ${m},${y} ${x},${y}`;
  }
  return `<defs><linearGradient id="${uid}" x2="0" y2="1"><stop stop-color="${color}" stop-opacity=".19"/><stop offset="1" stop-color="${color}" stop-opacity=".01"/></linearGradient></defs><path d="${p} L${w},${h} H0Z" fill="url(#${uid})"/><path d="${p}" stroke="${color}" fill="none" stroke-width="${w > 100 ? 2.7 : 2}" vector-effect="non-scaling-stroke"/>`;
}
function chart() {
  const a = series("询价", days),
    b = series("报价", days),
    max = Math.ceil(Math.max(4, ...a, ...b) / 4) * 4;
  return `<div class="plot">${Array.from({ length: 5 }, (_, i) => `<div style="top:${i * 25}%"><span>${max - (i * max) / 4}</span></div>`).join("")}
 <svg viewBox="0 0 600 175" preserveAspectRatio="none">${curve(a, colors[0], 600, 175, max, "a") + curve(b, colors[1], 600, 175, max, "b")}</svg>
 ${a
   .map(
     (v, i) =>
       `<small style="left:${(i * 100) / (days - 1)}%" title="${day(i - days + 1)} 询价 ${v} 报价 ${b[i]}">${
         i % Math.ceil(days / 7) == 0
           ? day(i - days + 1)
               .slice(5)
               .replace("-", "/")
           : ""
       }</small>`,
   )
   .join("")}</div>`;
}
function dashboard() {
  $("#content").innerHTML = `<div class="stats">${[
    "客户",
    "供应商",
    "产品",
    "报价",
  ]
    .map((k, i) => {
      let a = series(k, 10),
        delta = rows(k).filter((r) =>
          r.created.startsWith(S.today.slice(0, 7)),
        ).length;
      return `<section onclick="go('${k}')" style="--c:${colors[i]}"><div class="row"><i>${icon(nav[k])}</i>${k}总数</div><strong>${rows(k).length}</strong><div class="muted">本月新增 <b>+${delta}</b></div><svg class="spark" viewBox="0 -3 96 46">${curve(a, colors[i], 96, 40, Math.max(...a, 1), "s" + i)}</svg></section>`;
    })
    .join("")}</div>
 <div class="grid"><section><div class="row"><h2>询报价趋势</h2><select onchange="days=+this.value;dashboard();icons()">${[7, 14, 30].map((n) => `<option value="${n}" ${days == n ? "selected" : ""}>近 ${n} 天</option>`).join("")}</select></div>
 <p class="legend"><b></b>客户询价 <b></b>对外报价</p>${chart()}</section>
 <section><div class="row"><h2>跟进待办 <sup>${taskList().length}</sup></h2><button class="link" onclick="go('跟进')">查看全部 ${icon("chevron-right")}</button></div>
 ${
   taskList()
     .slice(0, 4)
     .map(
       (r) =>
         `<div class="task">${can() ? `<input aria-label="完成跟进" type="checkbox" onchange="done(${r.id})">` : ""}<button onclick="detail(${r.id})">${esc(label(r))}<small>${esc(show(r, "单位"))}</small></button><span class="pill ${r.data.下次跟进日 <= S.today ? "orange" : ""}">${r.data.下次跟进日 === S.today ? "今天" : r.data.下次跟进日 < S.today ? "逾期" : r.data.下次跟进日.slice(5)}</span></div>`,
     )
     .join("") || empty("暂无跟进计划")
 }</section></div>
 <section class="recent"><div class="row"><h2>最近新增客户</h2><button class="link" onclick="go('客户')">查看全部 ${icon("chevron-right")}</button></div>${table(rows("客户").slice(0, 5), ["公司", "国家", "联系人", "等级", "状态", "来源", "创建日期"])}</section>`;
}
function empty(t) {
  return `<center>${icon("inbox")} ${t}</center>`;
}
async function done(id) {
  let r = find(id);
  await api("save", { ...r, data: { ...r.data, 状态: "已完成" } });
  await load();
  toast("跟进已完成");
}

function table(rs, cols) {
  if (!rs.length) return empty("暂无记录");
  return `<div class="scroll"><table><thead><tr>${cols.map((n) => "<th>" + n + "</th>").join("")}<th>操作</th></tr></thead><tbody>${rs
    .map(
      (r) =>
        `<tr onclick="detail(${r.id})">${cols
          .map((n, i) => {
            let v =
              n == "创建日期"
                ? r.created
                : n == "名称"
                  ? label(r)
                  : n == "类别"
                    ? r.kind
                    : show(r, n);
            let text = esc(v);
            if (!i) text = `<strong>${text}</strong>`;
            if (n == "公司")
              text =
                `<span class="initial" style="--c:${colors[r.id % 4]}">${esc(v[0])}</span>` +
                text;
            if (n == "状态" || n == "等级")
              text = `<span class="pill ${["已成交", "合作中", "已完成", "A"].includes(v) ? "green" : ["已报价", "S"].includes(v) ? "orange" : ""}">${text}</span>`;
            return `<td>${text}</td>`;
          })
          .join("")}<td class="link">详情</td></tr>`,
    )
    .join("")}</tbody></table></div>`;
}
function list() {
  let f = S.fields[page] || {},
    key = Object.keys(f).find((n) => n == "状态" || n == "产品" || n == "分类");
  let options = key ? [...new Set(rows(page).map((r) => show(r, key)))] : [];
  $("#content").innerHTML =
    `<section><div class="row tools"><input placeholder="搜索当前列表" value="${esc(query)}" oninput="query=this.value;refresh()">
 ${key ? `<select onchange="filter=this.value;refresh()"><option value="">全部${key}</option>${options.map((o) => `<option ${filter === o ? "selected" : ""}>${esc(o)}</option>`).join("")}</select>` : ""}
 ${page == "跟进" ? `<label><input type="checkbox" ${dueOnly ? "checked" : ""} onchange="dueOnly=this.checked;refresh()">仅到期待办</label>` : ""}<span id="count"></span></div><div id="list"></div></section>`;
  function refresh() {
    let rs = (
      page == "回收站"
        ? S.rows.filter((r) => r.deleted)
        : dueOnly
          ? due()
          : rows(page)
    ).filter((r) => matches(r, query) && (!filter || show(r, key) == filter));
    if (page == "供货价") rs.sort((a, b) => a.data.单价元 - b.data.单价元);
    $("#count").textContent = "共 " + rs.length + " 条";
    $("#list").innerHTML = table(
      rs,
      key || S.fields[page]
        ? Object.keys(f).slice(0, 6).concat("创建日期")
        : ["名称", "类别", "创建日期"],
    );
    icons();
  }
  window.refresh = refresh;
  refresh();
}
function openBox(name, body) {
  if ($("#toast")) document.body.append($("#toast"));
  modal.innerHTML = `<div class="row bar"><h2>${esc(name)}</h2><button aria-label="关闭" onclick="modal.close()">${icon("x")}</button></div><div class="body">${body}</div>`;
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
  icons();
}
function quick() {
  openBox(
    "快速新建",
    `<div class="form">${Object.keys(S.fields)
      .map(
        (k) =>
          `<button class="outline" onclick="edit('${k}')">${icon(nav[k])}新增${k}</button>`,
      )
      .join("")}</div>`,
  );
}
function detail(id) {
  const r = find(id),
    k = r.kind,
    d = r.data;
  const linked = rows().filter((o) =>
    Object.entries(S.fields[o.kind]).some(([n, f]) => f.ref && o.data[n] == id),
  );
  const related = Object.keys(S.fields).filter((t) =>
    linked.some((o) => o.kind == t),
  );
  const addLinks = {
    客户: ["跟进", "联系人", "询价", "报价"],
    供应商: ["跟进", "联系人", "供货价"],
    产品: ["供货价", "询价"],
    询价: ["供货价", "报价"],
    供货价: ["报价"],
  };
  openBox(
    k + " · " + label(r),
    `<div class="row wrap">${
      r.deleted
        ? can()
          ? `<button class="primary" onclick="removeRow(${id},0)">恢复记录</button>`
          : ""
        : `${
            can()
              ? `${k != "文件" ? `<button class="primary" onclick="edit('${k}',${id})">${k == "报价" ? "复制为新版" : "编辑"}</button>` : ""}
 ${[...(addLinks[k] || []), ...(S.fields.文件.关联.ref.split(",").includes(k) ? ["文件"] : [])].map((t) => `<button class="outline" onclick="edit('${t}',0,${id})">+ ${t}</button>`).join("")}
 <button class="danger" onclick="removeRow(${id},1)">删除</button>`
              : ""
          }
 ${k == "文件" ? `<a href="/api/file/${id}">下载附件</a>` : ""}
 ${k == "报价" ? `<button class="outline" onclick="printQuote(${id})">打印 / PDF</button><a href="/api/excel/报价?quote=${id}">客户版 Excel</a>` : ""}`
    }</div>
 ${[r, ...linked]
   .filter(
     (o) =>
       o.kind == "文件" && !o.deleted && /\.(png|jpe?g)$/i.test(o.data.文件名),
   )
   .map(
     (o) =>
       `<img class="thumb" alt="附件图片" src="/api/file/${o.id}?image=1">`,
   )
   .join("")}
 <dl><div><dt>编号</dt><dd>#${id}</dd></div><div><dt>创建日期</dt><dd>${r.created}</dd></div>${Object.keys(
   S.fields[k],
 )
   .filter((n) => d[n])
   .map(
     (n) =>
       `<div><dt>${n}</dt><dd>${S.fields[k][n].ref ? `<button class="link" onclick="detail(${Number(d[n])})">${esc(show(r, n))}</button>` : esc(d[n])}</dd></div>`,
   )
   .join("")}</dl>
 ${related
   .map(
     (t) =>
       `<h3>关联${t}</h3>${table(
         linked.filter((o) => o.kind == t),
         Object.keys(S.fields[t]).slice(0, 4),
       )}`,
   )
   .join("")}`,
  );
}
async function removeRow(id, deleted) {
  if (deleted && !confirm("确定移入回收站？")) return;
  await api("save", { ...find(id), deleted });
  modal.close();
  await load();
}
const values = (form) => Object.fromEntries(new FormData(form));
function edit(k, id = 0, from = 0) {
  const src = find(from),
    record = find(id);
  const d = {
    下次跟进日: S.today,
    跟进日: S.today,
    比例: 20,
    汇率: 7,
    数量: 1,
    起订量: 1,
    ...record?.data,
  };
  if (src) {
    for (let [n, f] of Object.entries(S.fields[k]))
      if (f.ref) {
        if (f.ref.split(",").includes(src.kind)) d[n] = from;
        else if (src.data[n]) d[n] = src.data[n];
      }
    if (src.kind == "询价") d.数量 = src.data.数量;
    if (src.kind == "供货价") {
      d.采购单价元 = src.data.单价元;
      d.数量 = src.data.起订量;
      let q = find(src.data.询价);
      if (q) {
        d.客户 = q.data.客户;
        d.数量 = q.data.数量;
      }
    }
  }
  const inputs = Object.entries(S.fields[k])
    .filter(([n, f]) => !f.auto && n != "文件名")
    .map(([n, f]) => {
      let v = d[n] ?? "",
        attrs = `name="${n}" ${f.required ? "required" : ""}`;
      let opts = f.ref
        ? rows()
            .filter((r) => f.ref.split(",").includes(r.kind))
            .map((r) => [r.id, label(r)])
        : f.opts.map((o) => [o, o]);
      let control =
        f.ref || opts.length
          ? `<select ${attrs}>${f.ref ? '<option value="">请选择</option>' : ""}${opts.map(([a, b]) => `<option value="${esc(a)}" ${v == a ? "selected" : ""}>${esc(b)}</option>`).join("")}</select>`
          : n == "备注"
            ? `<textarea ${attrs}>${esc(v)}</textarea>`
            : `<input ${attrs} type="${f.number ? "number" : n.endsWith("日") ? "date" : n == "邮箱" ? "email" : "text"}" ${f.number ? 'min="0" step="any"' : ""} value="${esc(v)}">`;
      return `<label class="${n == "备注" ? "wide" : ""}">${n}${f.required ? " *" : ""}${control}</label>`;
    })
    .join("");
  openBox(
    (k == "报价" && id ? "复制" : id ? "编辑" : "新增") + k,
    `<form><div class="form">${k == "文件" ? '<input class="wide" type="file" name="file" required>' : ""}${inputs}</div>
 ${k == "报价" ? '<p>汇率为每单位外币折合人民币，额外费用按整单填写，比例单位为 %。</p><div class="calc"></div>' : ""}
 <footer><button type="button" class="outline" onclick="modal.close()">取消</button><button class="primary">保存${k}</button></footer></form>`,
  );
  let form = $("dialog form");
  if (k == "报价") {
    let seq = 0;
    form.oninput = async (e) => {
      if (e?.target.name == "供货价") {
        let o = find(e.target.value);
        if (o) {
          form.elements.产品.value = o.data.产品;
          form.elements.采购单价元.value = o.data.单价元;
        }
      }
      let num = ++seq,
        box = $(".calc"),
        v = values(form);
      if (!v.采购单价元) {
        box.textContent = "输入采购价后自动计算";
        return;
      }
      try {
        let p = await api("price", v);
        if (seq === num)
          box.textContent = `单价 ${p.单价}　总价 ${v.币种} ${p.总价}　预计利润 ¥${p.利润元}`;
      } catch (err) {
        if (seq === num) box.textContent = err.message;
      }
    };
    form.oninput();
  }
  form.onsubmit = async (e) => {
    e.preventDefault();
    let res =
      k == "文件"
        ? await api("upload", new FormData(form))
        : await api("save", {
            kind: k,
            id: k == "报价" ? 0 : id,
            rev: record?.rev,
            data: values(form),
          });
    await load();
    detail(res.id);
    toast("保存成功");
  };
}
function printQuote(id) {
  let r = find(id),
    d = r.data;
  openBox(
    "Quotation",
    `<div id="paper"><h1>QUOTATION · Q${id}</h1><p>Seller　${esc(d.卖方)}</p><p>Buyer　${esc(d.买方)}</p><p>Date　${r.created}　 Valid until　${esc(d.有效日 || "—")}</p><h2>${esc(d.商品)}</h2><p>${d.数量} × ${d.币种} ${d.单价}　${d.条款}</p><h2>Total　${d.币种} ${d.总价}</h2></div><button class="primary" onclick="window.print()">打印 / 另存为 PDF</button>`,
  );
}
function excel() {
  openBox(
    "Excel · " + page,
    `<a href="/api/excel/${page}">导出全部记录</a>${["客户", "供应商", "产品"].includes(page) ? `<p><a href="/api/excel/${page}?blank=1">下载导入模板</a></p><form><input type="file" name="file" required accept=".xlsx"><button class="primary">批量导入</button></form>` : "<p>关联字段以记录编号导出，仅供内部使用。</p>"}`,
  );
  if ($("dialog form"))
    $("dialog form").onsubmit = async (e) => {
      e.preventDefault();
      let result = await api("import/" + page, new FormData(e.target));
      modal.close();
      await load();
      toast("已导入 " + result.count + " 条记录");
    };
}
function settings() {
  $("#content").innerHTML =
    `<section><h2>${esc(S.user)} · ${S.role}</h2><p>${S.role == "演示" ? "当前为临时演示空间，数据会清理。请登录正式账号后录入业务资料。" : "团队成员共享本账套资料，请妥善保管账号。"}</p><div class="row wrap">
 ${S.role == "演示" ? '<button class="primary" onclick="login()">登录正式账号</button>' : '<button class="outline" onclick="account()">修改密码</button><button class="outline" onclick="logout()">退出登录</button>'}
 ${S.role == "管理员" ? '<button class="primary" onclick="account(true)">新增成员</button><a href="/api/backup">下载完整数据库备份</a>' : ""}</div></section>`;
}
function login() {
  account(false, true);
}
async function logout() {
  await api("logout", {});
  location.reload();
}
function account(create = false, sign = false) {
  openBox(
    sign ? "登录正式账号" : create ? "新增团队成员" : "修改密码",
    `<form>${sign || create ? '<label>用户名<input required name="name"></label>' : '<label>原密码<input type="password" required name="old"></label>'}
 <label>${sign ? "" : "新"}密码<input type="password" required minlength="10" name="password"></label>${create ? '<label>权限<select name="role"><option>只读</option><option>编辑</option></select></label>' : ""}
 <button class="primary">${sign ? "登录" : "保存"}</button></form>`,
  );
  $("dialog form").onsubmit = async (e) => {
    e.preventDefault();
    await api(sign ? "login" : "password", values(e.target));
    if (create) {
      modal.close();
      toast("成员已创建");
    } else location.reload();
  };
}
load();
