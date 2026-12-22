from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP


def date(offset=0):
    return (
        (datetime.now(timezone(timedelta(hours=8))) + timedelta(days=offset))
        .date()
        .isoformat()
    )


# * required, @ linked record, # decimal, | enumeration
schema = {
    "客户": "公司* 国家* 联系人 状态:新客户|跟进中|已报价|已寄样|已成交|休眠|流失 等级:A|S|B|C|D 邮箱 电话 类型 来源 标签 主营产品 网站 地址 目的港 币种 付款方式 负责人 备注",
    "供应商": "公司* 地区* 联系人 状态:待考察|合作中|暂停合作|黑名单 评分# 邮箱 电话 类型 主营产品 资质 证书到期日 网址 地址 产能 账期 OEM 标签 负责人 备注",
    "产品": "品名* 型号* 分类 英文名 规格 单位 HS编码 材质 包装 净重 长cm# 宽cm# 高cm# 备注",
    "联系人": "姓名* 单位*@客户,供应商 职位 电话 邮箱 WhatsApp 微信 语言 时区 备注",
    "跟进": "主题* 单位*@客户,供应商 方式:邮件|电话|微信|WhatsApp|会议|拜访 下次跟进日 状态:待办|已完成 跟进日 联系人 计划 备注",
    "询价": "需求* 客户*@客户 产品*@产品 数量*# 状态:待回复|比价中|已报价|关闭 目标价 币种 目的港 条款 截止日 备注",
    "供货价": "产品*@产品 供应商*@供应商 单价元*# 起订量*# 交期天# 含税:是|否 询价@询价 有效日 备注",
    "报价": "客户*@客户 产品*@产品 数量*# 币种:USD|EUR|GBP|CNY|JPY|AUD 总价= 状态:草稿|已发送|已接受|已拒绝 卖方* 条款:FOB|EXW|CIF|DDP|CFR 有效日 供货价@供货价 采购单价元*# 包装元# 运费元# 杂费元# 退税元# 汇率*# 模式:毛利率|加价率 比例*# 单价= 利润元= 买方= 商品= 询价@询价 备注",
    "文件": "文件名* 关联*@客户,供应商,产品,询价,报价,跟进 分类 备注",
}
fields = {}
for k, s in schema.items():
    fields[k] = {}
    for a in s.split():
        name, _, ref = a.partition("@")
        name, _, opts = name.partition(":")
        fields[k][name.rstrip("*#=")] = dict(
            required="*" in name,
            number="#" in name,
            auto="=" in name,
            ref=ref,
            opts=opts.split("|") if opts else [],
        )


def price(d):
    def val(k):
        return Decimal(d.get(k) or 0)

    q, r, p = val("数量"), val("汇率"), val("比例") / 100
    cost = (
        q * val("采购单价元")
        + val("包装元")
        + val("运费元")
        + val("杂费元")
        - val("退税元")
    )
    margin = d["模式"] == "毛利率"
    if cost <= 0 or q <= 0 or r <= 0 or (margin and p >= 1):
        raise ValueError("请检查成本、数量、汇率，毛利率须低于 100%")
    if d["币种"] == "CNY" and r != 1:
        raise ValueError("人民币汇率应为 1")

    def money(x):
        return x.quantize(Decimal(".01"), rounding=ROUND_HALF_UP)

    unit = money(cost / q / r / (1 - p) if margin else cost / q / r * (1 + p))
    total = money(unit * q)
    return dict(单价=str(unit), 总价=str(total), 利润元=str(money(total * r - cost)))


def samples(add):
    import random

    rng = random.Random(8)

    def days(n):
        return sorted(rng.choices(range(-55, 1), k=n))

    customers = []
    for i, t in enumerate(days(86)):
        region = ["德国", "美国", "英国", "法国", "日本", "澳大利亚"][i % 6]
        name = [
            "Nordic Living",
            "Atlas Imports",
            "Oak & Co.",
            "Maison Belle",
            "Sora Trading",
            "Pacific Home",
        ][i % 6]
        customers.append(
            add(
                "客户",
                dict(
                    公司=name + (" " + str(i + 1) if i < 80 else ""),
                    国家=region,
                    联系人=["Anna", "John", "Olivia", "Pierre", "Aki", "Leo"][i % 6],
                    状态=["跟进中", "已成交", "已报价"][i % 3],
                    等级="ASB"[i % 3],
                    来源="展会",
                ),
                t,
            )
        )
    suppliers = [
        add(
            "供应商",
            dict(公司=n + "家居有限公司", 地区=n[:2], 评分=str(90 + i), 状态="合作中"),
            -16 + i * 2,
        )
        for i, n in enumerate(
            [
                "深圳启明",
                "宁波万禾",
                "东莞晨光",
                "杭州森木",
                "广州优品",
                "佛山星田",
                "厦门青屿",
                "上海明悦",
            ]
        )
    ]
    products = [
        add(
            "产品",
            dict(品名=n, 型号="HT-20" + str(i), 分类="家居", 单位="PCS"),
            -18 + i * 3 // 2,
        )
        for i, n in enumerate(
            "双层保温杯 竹木收纳盒 陶瓷餐盘 便携咖啡壶 不锈钢餐具 亚麻桌布 玻璃水杯 硅胶餐垫 手冲咖啡套装 木质托盘 折叠水壶 香薰蜡烛".split()
        )
    ]
    for i, s in enumerate(suppliers):
        add(
            "供货价",
            dict(
                产品=products[i // 3],
                供应商=s,
                单价元=str(12 + i),
                起订量="100",
                交期天="15",
                含税="是",
            ),
            -8,
        )
    for i, t in enumerate(
        days(62)
        + [
            day
            for day, count in enumerate([3, 4, 6, 4, 3, 6, 7, 5, 2, 4, 6, 5, 3, 7], -13)
            for _ in range(count)
        ]
    ):
        add(
            "询价",
            dict(
                需求="批量采购 " + str(i + 1),
                客户=customers[-1 - i % 6],
                产品=products[i % 12],
                数量="500",
                状态="比价中",
            ),
            t,
        )
        if (i % 2 and i < 62) or (i >= 62 and rng.random() < 0.56):
            d = dict(
                客户=customers[-1 - i % 6],
                产品=products[i % 12],
                数量="500",
                币种="USD",
                采购单价元="18",
                汇率="7.1",
                比例="20",
                模式="毛利率",
                卖方="Haituo",
                条款="FOB",
                状态="已发送",
            )
            add("报价", d, t)
    for i, n in enumerate(
        [
            "确认保温杯样品颜色",
            "跟进秋季新品报价",
            "核对首批订货数量",
            "发送新版产品目录",
            "确认出厂交货时间",
            "沟通定制包装方案",
        ]
    ):
        add(
            "跟进",
            dict(
                主题=n,
                单位=customers[-1 - i] if i != 4 else suppliers[0],
                方式=["邮件", "微信", "电话"][i % 3],
                下次跟进日=date(i // 3),
                跟进日=date(-i),
                状态="待办",
            ),
            -i,
        )
