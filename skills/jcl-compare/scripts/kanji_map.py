"""Simplified Chinese -> Japanese shinjitai character map (subset).

Used only to compute rough lexical similarity between Japanese and Chinese
article text when generating alignment candidates. It is deliberately
partial: missing characters lower the score but never cause false matches.
Each token is <simplified><japanese>.
"""

_PAIRS = """
环環 护護 污汚 规規 划画 责責 务務 发発 经経 济済 业業 资資 质質 气気 废廃 弃棄 处処 罚罰
门門 县県 级級 员員 权権 应応 违違 设設 计計 评評 价価 监監 测測 报報 统統 标標 关関 为為
个個 进進 动動 实実 现現 对対 从従 开開 时時 间間 问問 题題 还還 机機 构構 组組 织織 区区
农農 渔漁 药薬 卫衛 产産 场場 装装 备備 种種 类類 样様 数数 据拠 势勢 热熱 电電 车車 辆両
运運 输輸 铁鉄 灾災 险険 损損 赔賠 偿償 诉訴 讼訟 纠糾 纷紛 调調 查査 检検 验験 认認 证証
许許 执執 职職 协協 议議 审審 记記 录録 传伝 训訓 练練 补補 贴貼 费費 财財 预預 综綜 节節
约約 优優 续続 态態 树樹 矿鉱 养養 饮飲 声声 辐輻 烟煙 尘塵 恶悪 层層 碳炭 变変 际際 讨討
论論 选選 举挙 网網 络絡 单単 营営 买買 卖売 让譲 转転 换換 乡郷 镇鎮 华華 东東 广広 编編
则則 总総 须須 闭閉 达達 额額 联連 临臨 紧緊 贮貯 迁遷 适適 收収 观観 况況 结結 书書 听聴
众衆 与与 获獲 义義 闻聞 尽尽 渎瀆 滥濫 负負 坏壊 灭滅 绝絶 濒瀕 遗遺 风風 历歴 迹跡 胜勝
红紅 线線 边辺 围囲 范範 确確 细細 办弁 顾顧 惠恵 减減 缓緩 释釈 严厳 宽寛 简簡 复復 杂雑
两両 亿億 专専 丰豊 乐楽 乱乱 亚亜 亲親 仅僅 仓倉 伤傷 侧側 债債 倾傾 储儲 儿児 兴興 军軍
净浄 凉涼 击撃 创創 剂剤 剧劇 劝勧 劳労 医医 厅庁 压圧 双双 叶葉 启啓 响響 团団 园園 图図
圣聖 块塊 坚堅 坛壇 垒塁 头頭 夺奪 奋奮 奖奨 妇婦 宁寧 宪憲 寻尋 导導 属属 岁歳 岛島 币幣
师師 带帯 庆慶 库庫 异異 张張 弹弾 强強 归帰 彻徹 忆憶 怀懐 恋恋 悬懸 惊驚 惩懲 战戦 户戸
扩拡 扫掃 拟擬 拥擁 择択 摄摂 斗闘 断断 无無 显顕 暂暫 术術 杀殺 极極 栏欄 档档 桥橋 欢歓
汇彙 汉漢 汤湯 沟溝 泽沢 洁潔 浓濃 涂塗 涉渉 润潤 渐漸 湾湾 湿湿 满満 滨浜 灯灯 灵霊 炉炉
炼錬 爱愛 状状 犹猶 独独 狭狭 猎猟 献献 疗療 盐塩 盖蓋 盘盤 础礎 积積 称称 稳穏 穷窮 竞競
笔筆 粮糧 纪紀 纯純 纲綱 纳納 纵縦 纸紙 终終 给給 继継 绩績 维維 绿緑 缔締 缩縮 罗羅 肃粛
胁脅 脑脳 脏臓 舍舎 艺芸 虑慮 见見 视視 览覧 觉覚 订訂 讯訊 讲講 访訪 识識 译訳 试試 话話
该該 详詳 语語 误誤 说説 请請 诸諸 读読 课課 谈談 谢謝 贡貢 败敗 货貨 购購 贯貫 贸貿 赋賦
赖頼 赞賛 赠贈 趋趨 跃躍 践践 轮輪 软軟 轻軽 载載 较較 辅補 辖轄 过過 远遠 迟遅 递逓 邮郵
邻隣 鉴鑑 钢鋼 银銀 锁鎖 错錯 键鍵 长長 闲閑 阀閥 阅閲 队隊 阳陽 阴陰 阶階 陆陸 陈陳 随随
隐隠 难難 雾霧 页頁 项項 顺順 领領 频頻 颜顔 飞飛 馆館 驱駆 鱼魚 鸟鳥 齐斉 龄齢 后後
务務 筑築 构構 气気 体体 态態 确確 论論 满満 质質
"""

S2J: dict[str, str] = {}
for tok in _PAIRS.split():
    if len(tok) == 2 and tok[0] != tok[1]:
        S2J.setdefault(tok[0], tok[1])

# Japanese-only variant forms that should compare equal to the shinjitai form.
J_VARIANTS = {"樣": "様", "國": "国", "權": "権", "條": "条", "與": "与"}


def to_common(text: str) -> str:
    """Map simplified Chinese / variant chars to Japanese shinjitai for comparison."""
    return "".join(S2J.get(c, J_VARIANTS.get(c, c)) for c in text)
