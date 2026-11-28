# 075 低模游戏道具：炼金三烛烛台

低多边形游戏道具资产，平面着色（flat shading），干净拓扑。黄铜车削底座与烛杆：宽足底座收成细杆，杆顶一枚中央烛杯，两条 S 形侧臂从杆身 z 0.205 处向外弯出，各托一枚烛杯；三支象牙白蜡烛立在烛杯里，烛顶各一根小灯芯与一朵泪滴形火焰，烛身两侧各挂两道凝固蜡滴，烛杯底各有一滩蜡。接 047 炼金实验室场景的道具线。

## 结构

- 黄铜底座与烛杆（BaseStem）：车削轮廓 19 个断面、16 段；足底半径 0.108（z 0.012）、杆身半径 0.017–0.027、杆顶 z 0.28
- 侧臂（ArmLeft_0–3 / ArmRight_0–3）：每条 4 段两点直管（半径 0.007、8 段），折线点 (0.016, 0, 0.205) → (0.055, 0, 0.208) → (0.095, 0, 0.222) → (0.125, 0, 0.240) → (0.14, 0, 0.252)，左右镜像；臂根各一枚半径 0.010 黄铜球盖住接缝
- 烛杯（CupCenter / CupLeft / CupRight）：车削浅碗轮廓 5 个断面、16 段；外径 0.044、碗深 0.018；中央杯底 z 0.28，两侧杯底 z 0.252
- 蜡烛（CandleCenter / CandleLeft / CandleRight）：锥台 r 0.011→0.010、12 段；中央烛 z 0.286–0.360（高 0.074），两侧烛 z 0.258–0.318（高 0.060）
- 蜡池（WaxPuddle*）：薄圆盘 r 0.020、厚 0.002，贴在烛杯底、围在烛根周围
- 灯芯（Wick*）：锥台 r 0.0016→0.0012、高 0.008，深棕
- 火焰（Flame*）：泪滴形车削轮廓 6 个断面、12 段；高 0.044、最大半径 0.013；底座 z = 烛顶 + 0.006，与灯芯顶重叠 0.002
- 蜡滴（Drip*_0 / Drip*_1）：泪滴形车削轮廓 5 个断面、8 段；高 0.024、最大半径 0.006，从烛顶边缘向下挂，中心偏离烛轴 (烛半径 − 0.001)，滴身嵌进烛壁 0.001
- 整体约 0.368 m 宽 × 0.410 m 高 × 0.216 m 深

## 面数

- 总面数：1558（三角面 488，四边面 1070，N-gon 0）
- BaseStem：304
- ArmRight_0：24
- ArmRight_1：24
- ArmRight_2：24
- ArmRight_3：24
- ArmJointRight：48
- ArmLeft_0：24
- ArmLeft_1：24
- ArmLeft_2：24
- ArmLeft_3：24
- ArmJointLeft：48
- CupCenter：80
- CandleCenter：36
- WaxPuddleCenter：36
- WickCenter：18
- FlameCenter：72
- DripCenter_0：40
- DripCenter_1：40
- CupLeft：80
- CandleLeft：36
- WaxPuddleLeft：36
- WickLeft：18
- FlameLeft：72
- DripLeft_0：40
- DripLeft_1：40
- CupRight：80
- CandleRight：36
- WaxPuddleRight：36
- WickRight：18
- FlameRight：72
- DripRight_0：40
- DripRight_1：40

## 绕向自检

车削件（BaseStem / Cup* / Flame* / Drip*）用轮廓段法线检查；其余部件用质心法检查。

- BaseStem：轮廓段法线检查，内翻面 0
- CupCenter：轮廓段法线检查，内翻面 0
- FlameCenter：轮廓段法线检查，内翻面 0
- DripCenter_0：轮廓段法线检查，内翻面 0
- DripCenter_1：轮廓段法线检查，内翻面 0
- CupLeft：轮廓段法线检查，内翻面 0
- FlameLeft：轮廓段法线检查，内翻面 0
- DripLeft_0：轮廓段法线检查，内翻面 0
- DripLeft_1：轮廓段法线检查，内翻面 0
- CupRight：轮廓段法线检查，内翻面 0
- FlameRight：轮廓段法线检查，内翻面 0
- DripRight_0：轮廓段法线检查，内翻面 0
- DripRight_1：轮廓段法线检查，内翻面 0
- ArmRight_0：内翻面 0
- ArmRight_1：内翻面 0
- ArmRight_2：内翻面 0
- ArmRight_3：内翻面 0
- ArmJointRight：内翻面 0
- ArmLeft_0：内翻面 0
- ArmLeft_1：内翻面 0
- ArmLeft_2：内翻面 0
- ArmLeft_3：内翻面 0
- ArmJointLeft：内翻面 0
- CandleCenter：内翻面 0
- WaxPuddleCenter：内翻面 0
- WickCenter：内翻面 0
- CandleLeft：内翻面 0
- WaxPuddleLeft：内翻面 0
- WickLeft：内翻面 0
- CandleRight：内翻面 0
- WaxPuddleRight：内翻面 0
- WickRight：内翻面 0

## 实测间隙

- 侧臂起点 x 0.016 − 杆身在 z 0.205 处半径 0.0220 = 嵌进杆身 0.0060（设计楔合）
- 侧臂末端 (0.14, 0, 0.252) 与侧烛杯底中心重合，间隙 0.000
- Center：烛底 z 0.286，高出杯底 0.006、低于杯沿 0.012
- Center：火焰底座 z 0.366，灯芯顶 z 0.368，重叠 0.002
- Center：蜡滴中心偏离 0.0092，烛身在该高度半径 0.0102，滴身嵌进烛壁 0.001
- Center：蜡池 z 0.281–0.283、半径 0.020，杯内径 0.036、烛半径 0.011
- Left：烛底 z 0.258，高出杯底 0.006、低于杯沿 0.012
- Left：火焰底座 z 0.324，灯芯顶 z 0.326，重叠 0.002
- Left：蜡滴中心偏离 0.0092，烛身在该高度半径 0.0102，滴身嵌进烛壁 0.001
- Left：蜡池 z 0.253–0.255、半径 0.020，杯内径 0.036、烛半径 0.011
- Right：烛底 z 0.258，高出杯底 0.006、低于杯沿 0.012
- Right：火焰底座 z 0.324，灯芯顶 z 0.326，重叠 0.002
- Right：蜡滴中心偏离 0.0092，烛身在该高度半径 0.0102，滴身嵌进烛壁 0.001
- Right：蜡池 z 0.253–0.255、半径 0.020，杯内径 0.036、烛半径 0.011

## 材质

- Frame_Brass：底座 / 烛杆 / 侧臂 / 烛杯黄铜（metallic 0.7，roughness 0.35）
- Candle_Wax：蜡烛 / 蜡滴 / 蜡池象牙白（roughness 0.55）
- Wick_Dark：灯芯深棕（roughness 0.9）
- Flame_Glow：火焰暖橙（Emission 1.2，混合 70%，roughness 0.4）

## 渲染

- Blender 5.3 / Eevee，1024x1024，三点式影棚灯光，40mm 镜头
- 相机自动取景（fit_camera_to_objects，目标填充 78%，方向 (0, -1, 0.35)）
- 线框图：同角度，美观渲染 + 真实投影边线叠加（可见边判定）
