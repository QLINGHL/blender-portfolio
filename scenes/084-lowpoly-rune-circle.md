# 084 低模游戏道具：炼金符文法阵

低多边形游戏道具资产，平面着色（flat shading），干净拓扑。法阵类首次做——此前全是器皿/角色/家具，扁平地面件是新几何类型。深灰石质圆盘平放在地面（z=0）上，盘面三枚同心金环，内环里一个青色六芒星（两个重叠三角形，顶点落在内环上），中环与外环之间 24 个几何凸起的符文刻度（径向短条与菱形交替），中心一枚小金圆 + 青色圆点。所有符文均为几何凸起，不是贴图。接 047 炼金实验室场景的道具线。

## 结构

- 底座圆盘（BaseDisc）：车削轮廓 5 个断面、48 段；z 0–0.012，半径 0.600，边缘倒角收至 0.580
- RingOuter：环形平板，内径 0.500 / 外径 0.530、48 段；z 0.012–0.020，金色
- RingMiddle：环形平板，内径 0.380 / 外径 0.410、40 段；z 0.012–0.020，金色
- RingInner：环形平板，内径 0.240 / 外径 0.270、32 段；z 0.012–0.020，金色
- 六芒星（HexBar_T0_0~2 / HexBar_T1_0~2）：两个等边三角形，顶点半径 0.240（= 内环内径，顶点落在环上），边长 0.4157，条宽 0.020；三角 A 顶 z 0.020，三角 B 顶 z 0.021（B 高 0.001，避免两三角交叉处顶面共面 z-fighting）
- 符文刻度 ×24（RuneBar_00~22 / RuneDiamond_01~23）：中环与外环之间，中心半径 0.455，径向跨度 0.430–0.480；偶数号为径向短条（长 0.050、宽 0.014），奇数号为菱形（对角线 0.035，一条对角线沿径向），每 15° 一个，z 0.012–0.020
- 中心圆（CentreDisc）：圆柱 r 0.060、24 段；z 0.012–0.020，金色
- 中心点（CentreDot）：圆柱 r 0.022、12 段；z 0.012–0.026，青色
- 整体约 1.200 m 宽 × 1.200 m 深 × 0.026 m 高

## 面数

- 总面数：1008（三角面 120，四边面 888，N-gon 0）
- BaseDisc：240
- RingOuter：192
- RingMiddle：160
- RingInner：128
- HexBar_T0_0：6
- HexBar_T0_1：6
- HexBar_T0_2：6
- HexBar_T1_0：6
- HexBar_T1_1：6
- HexBar_T1_2：6
- RuneBar_00：6
- RuneDiamond_01：6
- RuneBar_02：6
- RuneDiamond_03：6
- RuneBar_04：6
- RuneDiamond_05：6
- RuneBar_06：6
- RuneDiamond_07：6
- RuneBar_08：6
- RuneDiamond_09：6
- RuneBar_10：6
- RuneDiamond_11：6
- RuneBar_12：6
- RuneDiamond_13：6
- RuneBar_14：6
- RuneDiamond_15：6
- RuneBar_16：6
- RuneDiamond_17：6
- RuneBar_18：6
- RuneDiamond_19：6
- RuneBar_20：6
- RuneDiamond_21：6
- RuneBar_22：6
- RuneDiamond_23：6
- CentreDisc：72
- CentreDot：36

## 绕向自检

车削件（BaseDisc）用轮廓段法线检查；环形平板（RingOuter / RingMiddle / RingInner）用环板解析检查（顶面 +Z、底面 -Z、外壁向外、内壁向内）；其余凸部件（六芒星条、符文刻度、中心圆/点）用质心法检查。

- BaseDisc：轮廓段法线检查，内翻面 0
- RingOuter：环板解析检查，内翻面 0
- RingMiddle：环板解析检查，内翻面 0
- RingInner：环板解析检查，内翻面 0
- HexBar_T0_0：内翻面 0
- HexBar_T0_1：内翻面 0
- HexBar_T0_2：内翻面 0
- HexBar_T1_0：内翻面 0
- HexBar_T1_1：内翻面 0
- HexBar_T1_2：内翻面 0
- RuneBar_00：内翻面 0
- RuneDiamond_01：内翻面 0
- RuneBar_02：内翻面 0
- RuneDiamond_03：内翻面 0
- RuneBar_04：内翻面 0
- RuneDiamond_05：内翻面 0
- RuneBar_06：内翻面 0
- RuneDiamond_07：内翻面 0
- RuneBar_08：内翻面 0
- RuneDiamond_09：内翻面 0
- RuneBar_10：内翻面 0
- RuneDiamond_11：内翻面 0
- RuneBar_12：内翻面 0
- RuneDiamond_13：内翻面 0
- RuneBar_14：内翻面 0
- RuneDiamond_15：内翻面 0
- RuneBar_16：内翻面 0
- RuneDiamond_17：内翻面 0
- RuneBar_18：内翻面 0
- RuneDiamond_19：内翻面 0
- RuneBar_20：内翻面 0
- RuneDiamond_21：内翻面 0
- RuneBar_22：内翻面 0
- RuneDiamond_23：内翻面 0
- CentreDisc：内翻面 0
- CentreDot：内翻面 0

## 实测间隙

- 三枚环同心，中心均为 (0, 0)；外环内径 0.500 与中环外径 0.410 间距 0.090，中环内径 0.380 与内环外径 0.270 间距 0.110
- 六芒星顶点半径 0.240，内环内径 0.240，间隙 0.000（顶点落在环上，设计接触）
- 符文刻度径向跨度 0.430–0.480，离中环外径 0.020、离外环内径 0.020
- 中心圆半径 0.060，内环内径 0.240，间隙 0.180
- 底座底面 z 0.000 落地，顶面 z 0.012；三枚环 / 六芒星 / 符文刻度底面 z 0.012，与盘面齐平贴合
- 六芒星三角 A 顶 z 0.020、三角 B 顶 z 0.021，B 高 0.001（防交叉处 z-fighting）
- 符文刻度 24 个，角间距 15.0°，径向短条 12 个、菱形 12 个

## 材质

- Base_Stone：底座圆盘深灰石质（roughness 0.85）
- Ring_Gold：三枚环 / 符文刻度 / 中心圆金色（metallic 0.8，roughness 0.35）
- Hex_Arcane：六芒星 / 中心点青色（metallic 0.2，roughness 0.4）

## 渲染

- Blender 5.3 / Eevee，1024x1024，三点式影棚灯光，40mm 镜头
- 相机自动取景（fit_camera_to_objects，目标填充 78%，方向 (0, -1, 1.2) 高俯角；扁平地面件不用 side 平视，平视几乎看不见——083 教训）
- 线框图：同角度，美观渲染 + 真实投影边线叠加（可见边判定）
