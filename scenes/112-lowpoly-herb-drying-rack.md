# 112 低模游戏道具：炼金草药晾晒架

低多边形游戏道具资产，平面着色（flat shading），干净拓扑。木质晾架（两根立柱 + 脚撑 + 上下两根横杆）上用麻绳环吊着四束草药（鼠尾草 / 薰衣草 / 洋甘菊 / 薄荷，四色），架底一只木篮里平放着三株散草药，顶杆上还挂着一张羊皮纸吊牌。接 047 炼金实验室场景的道具线；晾晒架与悬挂草药束类首次——此前全是器皿/角色/场景件，带悬挂束的木质晾架是新几何类型。

## 结构

- 立柱（Post_L / Post_R）：木柱 0.030×0.030×0.520 m，x ±0.26，z 0–0.52
- 脚撑（Foot_L / Foot_R）：深色木条 0.040×0.160×0.025 m，沿 Y 向，z 0–0.025
- 横杆：顶杆 0.560 m 长、0.03×0.03，z 0.505；中杆 0.560 m 长、0.025×0.025，z 0.340；两端各埋进立柱 0.005
- 草药束（Bundle_Sage / Lavender / Chamomile / Mint）：倒锥体，8 段，上 r 0.010、下 r 0.042、高 0.110；顶杆两束 x -0.16 / 0.12，中杆两束 x -0.06 / 0.21
- 茎（Stem_*）：麻绳色细圆柱 r 0.004，连横杆底与束顶
- 系环（Tie_*）：麻绳圆环，中心线圆 R 0.027（顶杆）/0.024（中杆）、管 r 0.0045，绕在横杆上
- 叶刺（Leaf_*_1–6）：每束 6 支小锥，r 0.008、长 0.035，绕束底边缘向下向外张开
- 木篮（Basket + 4 侧壁）：底板 0.240×0.140×0.015 m，中心 (0.08, 0, 0.0075)，侧壁高 0.040；篮内三株平放草药（Sprig_1–3），长 0.10 m
- 吊牌（HangTag）：羊皮纸 0.035×0.002×0.050 m，x 0.225，麻绳吊线连顶杆
- 整体约 0.560 m 宽 × 0.160 m 深 × 0.536 m 高

## 面数

- 总面数：870（三角面 448，四边面 422，N-gon 0）
- Post_L：6
- Foot_L：6
- Post_R：6
- Foot_R：6
- TopBar：6
- MidBar：6
- Tie_Sage：72
- Stem_Sage：18
- Bundle_Sage：24
- Leaf_Sage_1：12
- Leaf_Sage_2：12
- Leaf_Sage_3：12
- Leaf_Sage_4：12
- Leaf_Sage_5：12
- Leaf_Sage_6：12
- Tie_Lavender：72
- Stem_Lavender：18
- Bundle_Lavender：24
- Leaf_Lavender_1：12
- Leaf_Lavender_2：12
- Leaf_Lavender_3：12
- Leaf_Lavender_4：12
- Leaf_Lavender_5：12
- Leaf_Lavender_6：12
- Tie_Chamomile：72
- Stem_Chamomile：18
- Bundle_Chamomile：24
- Leaf_Chamomile_1：12
- Leaf_Chamomile_2：12
- Leaf_Chamomile_3：12
- Leaf_Chamomile_4：12
- Leaf_Chamomile_5：12
- Leaf_Chamomile_6：12
- Tie_Mint：72
- Stem_Mint：18
- Bundle_Mint：24
- Leaf_Mint_1：12
- Leaf_Mint_2：12
- Leaf_Mint_3：12
- Leaf_Mint_4：12
- Leaf_Mint_5：12
- Leaf_Mint_6：12
- Basket：6
- BasketWall_F：6
- BasketWall_B：6
- BasketWall_L：6
- BasketWall_R：6
- Sprig_1：12
- Sprig_2：12
- Sprig_3：12
- HangTag：6
- TagTwine：18

## 绕向自检

麻绳系环用圆环中心线法检查；其余凸部件（立柱、脚撑、横杆、茎、束体、叶刺、木篮、吊牌）用质心法检查。

- Tie_Sage：圆环中心线法线检查，内翻面 0
- Tie_Lavender：圆环中心线法线检查，内翻面 0
- Tie_Chamomile：圆环中心线法线检查，内翻面 0
- Tie_Mint：圆环中心线法线检查，内翻面 0
- Post_L：内翻面 0
- Foot_L：内翻面 0
- Post_R：内翻面 0
- Foot_R：内翻面 0
- TopBar：内翻面 0
- MidBar：内翻面 0
- Stem_Sage：内翻面 0
- Bundle_Sage：内翻面 0
- Leaf_Sage_1：内翻面 0
- Leaf_Sage_2：内翻面 0
- Leaf_Sage_3：内翻面 0
- Leaf_Sage_4：内翻面 0
- Leaf_Sage_5：内翻面 0
- Leaf_Sage_6：内翻面 0
- Stem_Lavender：内翻面 0
- Bundle_Lavender：内翻面 0
- Leaf_Lavender_1：内翻面 0
- Leaf_Lavender_2：内翻面 0
- Leaf_Lavender_3：内翻面 0
- Leaf_Lavender_4：内翻面 0
- Leaf_Lavender_5：内翻面 0
- Leaf_Lavender_6：内翻面 0
- Stem_Chamomile：内翻面 0
- Bundle_Chamomile：内翻面 0
- Leaf_Chamomile_1：内翻面 0
- Leaf_Chamomile_2：内翻面 0
- Leaf_Chamomile_3：内翻面 0
- Leaf_Chamomile_4：内翻面 0
- Leaf_Chamomile_5：内翻面 0
- Leaf_Chamomile_6：内翻面 0
- Stem_Mint：内翻面 0
- Bundle_Mint：内翻面 0
- Leaf_Mint_1：内翻面 0
- Leaf_Mint_2：内翻面 0
- Leaf_Mint_3：内翻面 0
- Leaf_Mint_4：内翻面 0
- Leaf_Mint_5：内翻面 0
- Leaf_Mint_6：内翻面 0
- Basket：内翻面 0
- BasketWall_F：内翻面 0
- BasketWall_B：内翻面 0
- BasketWall_L：内翻面 0
- BasketWall_R：内翻面 0
- Sprig_1：内翻面 0
- Sprig_2：内翻面 0
- Sprig_3：内翻面 0
- HangTag：内翻面 0
- TagTwine：内翻面 0

## 实测间隙

- 横杆两端 x ±0.280，立柱外侧面 x ±0.275，杆端埋进立柱 0.005
- 系环中心线 R 0.0270（顶杆）/ 0.0240（中杆），管 r 0.0045，环内缘离杆心 0.0225 / 0.0195，杆半对角 0.0212 / 0.0177，环套住横杆、余量 0.0013 / 0.0018
- 顶杆束叶尖 z 0.3308，中杆束顶 z 0.3075，上下束垂直净空 0.0233
- 顶杆 B 束右缘 x 0.162，中杆 D 束左缘 x 0.168，x 向间隙 0.006
- 顶杆 A 束右缘 x -0.118，中杆 C 束左缘 x -0.102，x 向间隙 0.016
- 木篮 x -0.040–0.200，立柱内面 x ±0.245，间隙 0.045
- 吊牌 x 0.2075–0.2425，立柱内面 x 0.245，间隙 0.0025
- 中杆束叶尖 z 0.1683，篮壁顶 z 0.055，净空 0.1133

## 材质

- Rack_Wood：立柱 / 中杆 / 篮侧壁木材（roughness 0.8）
- Rack_WoodDark：脚撑 / 顶杆 / 篮底深色木材（roughness 0.85）
- Rack_Twine：麻绳系环 / 茎 / 吊线（roughness 0.9）
- Rack_Herb_Sage / Lavender / Chamomile / Mint：四色草药（roughness 0.85）
- Rack_Sprig_1–3：篮内散草药（与束色对应）
- Rack_Parchment：羊皮纸吊牌（roughness 0.85）

## 渲染

- Blender 5.3 / Eevee，1024x1024，三点式影棚灯光，40mm 镜头
- 相机自动取景（fit_camera_to_objects，目标填充 78%，方向 (0.45, -0.85, 0.30) 右前 3/4 视角；四束草药、木篮与吊牌均可见）
- 线框图：同角度，美观渲染 + 真实投影边线叠加（可见边判定）
- 备注：木材与草药在影棚光下偏淡，是仓库既有影棚风格（同 053/058/059/068）

## 113 质检更正（2026-12-05）

- 顶杆束叶尖 z 由 0.3344 更正为 0.3308；上下束垂直净空由 0.0269 更正为 0.0233。
- 中杆束叶尖 z 由 0.1719 更正为 0.1683；中杆束叶尖离篮壁净空由 0.1169 更正为 0.1133。
- 根因：构建脚本的 LEAF_DROP 公式把叶刺方向的水平分量 0.55 按 (0.55, 0.55) 双计，|direction| 算成 1.1412；实际方向是 (0.55·cosA, 0.55·sinA, −0.835)，0.55 是水平合量，|direction| = sqrt(0.55²+0.835²) = 0.9999，真实叶尖下坠 0.0292 不是 0.0256。网格本身按归一化方向生成、几何正确，只有本笔记与脚本打印值算错；四处净空仍为正、无穿插，资产无需返工。构建脚本的 LEAF_DROP 公式已同步更正。
- 补充实测（113）：叶尖径向 0.0573，超出束身 r 0.042 约 0.0153；叶基环最远径向 0.0440（连续最大值 0.0447），探出束壁 0.002；散草药底 z 0.0159，离篮底板顶 0.0009（6 段离散环最低点）。
