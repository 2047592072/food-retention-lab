import pandas as pd


def funnel(sessions, platform="全部", strict=False):
    s = sessions[sessions.ok.eq(1)]
    if strict:
        s = s[s.reversed.eq(0)]
    if platform != "全部":
        s = s[s.os.eq(platform)]
    frame = pd.DataFrame({"步骤": ["打开", "搜索", "浏览商家", "加购", "结算", "支付"],
                          "会话数": [s.loc[s.depth.ge(k), "n"].sum() for k in range(1, 7)]})
    prev = frame.会话数.shift()
    frame["流失会话"] = prev - frame.会话数
    frame["环节转化率 (%)"] = (100*frame.会话数/prev).round(2)
    frame["环节流失率 (%)"] = (100*frame.流失会话/prev).round(2)
    return frame
