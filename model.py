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
    add(
        "客户",
        dict(
            公司="Nordic Living",
            国家="德国",
            联系人="Anna",
            状态="跟进中",
            等级="A",
            来源="展会",
        ),
    )
