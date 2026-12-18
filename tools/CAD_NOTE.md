# CAD の道具の使い方（SolidCraft 0.21 を Python から動かす）

規格の話ではなく、CAD の使い方です。SolidCraft は無料で、https://solidcraft.io/ から手に入ります。`check/sc.py` が命令を JSON に書いて、`solidcraft-cli` で実行します。`solidcraft-cli` が見つからないときは、環境変数 `SOLIDCRAFT_CLI` にその場所を入れてください。動く見本は `tools/example.py` です（先に読んで、1回動かしてください）。

## 基本

```python
import sys
sys.path.insert(0, "check")                                # このフォルダのいちばん上で動かすとき
import sc
s = sc.Script()
s.box("A", x0, x1, y0, y1, z0, z1)                         # 直方体（新しい物体 A）
s.box("A", x0, x1, y0, y1, z0, z1, op="cut", target="A")   # A から削る。op="join" なら足す
s.cyl("B", "X", r, a0, a1, c=(y, z))                       # X 軸に平行な円柱。c は残りの2座標
                                                            #   "Y" なら c=(x, z)、"Z" なら c=(x, y)
sk = s.sketch("XY", z0, loops=[sc.polygon(pts)])           # 平面の輪郭。pts は (x, y) の列
s.extrude(sk, 高さ, "C")                                    # +Z へ押し出す
s.combine("A", ["B", "C"], "join")                          # B と C を A に足す（B、C は消える）
s.combine("A", ["B"], "cut")                                # 削る。"intersect" は共通部分。keep=True で道具を残す
s.move(["A"], axis=(0, 0, 1), angle=90.0, translate=(dx, dy, dz))   # 原点を通る軸まわりに回し、平行移動
s.turn(["A"], point, direction, angle)                      # 任意の点を通る軸まわりに回す（度）
s.color(["A"], "#26272b")
s.export(path, ["A"], fmt="stl")                            # "step" も同じ
ok, res, err = sc.run(s.write("x.json"), save="x.solidcraft", json_out="out.json")
```

- `res` は、命令ごとの結果のリストです（命令の順）。失敗すると `ok` が False で、`err` に理由が入ります。
- 保存した設計に続けて実行するには、`sc.run(script, design_in="x.solidcraft", ...)`。姿勢を変えて干渉を調べるときに使います。
- 絵：`sc.snapshot("x.solidcraft", "x.png", camera=dict(target=[x, y, z], yaw=0.8, pitch=0.5, distance=220, fov=0.5))`

## スケッチの平面

| 平面 | スケッチの座標 | 押し出す向き | offset |
|---|---|---|---|
| `"XY"` | (X, Y) | +Z | Z の位置 |
| `"YZ"` | (Y, Z) | +X | X の位置 |
| `"XZ"` | (X, **−Z**) | +Y | Y の位置 |

- 輪郭は、閉じた線の列です。`("L", p0, p1)` は直線、`("A", p0, p1, through)` は3点を通る円弧。多角形は `sc.polygon(pts)`。
- 回転体：`s.add("solid.revolve", sketch=sk, axis="Z", body_name="D")`（原点を通る軸まわり）。

## STEP の読み込み

```python
s.add("file.insert_step", path="…/port_blank.step", name="P1", matrix=[c, -s, 0, x,  s, c, 0, y,  0, 0, 1, 0])
```

- `matrix` は 3×4 の行列（行ごと）です。置き方 `(x, y, heading)` なら `c = cos(heading)`、`s = sin(heading)`。
- 物体の名前は、STEP の中の名前のままです（`PORT_BLANK`、`ROTOR`、`CAP`、`LOCK_KEY` など）。同じ STEP を2回読むと、2つ目は `PORT_BLANK (2)` になります。

## 検査

```python
s.add("inspect.interference", bodies=[...])     # → {"interferences": [{"a", "b", "volume_mm3"}], "unchecked": [...]}
s.add("inspect.compare", a="REF", b="ENV", tolerance=0.03)   # → {"identical", "verdict", "regions", "deviation"}
s.add("inspect.measure", bodies=["A"])          # → {"bodies": [{"volume_mm3", "bbox": {"min", "max"}}]}
```

- `unchecked` に組が出たら、その組は判定できていません。干渉なしと数えないでください。
- 面の丸め・面取り：`s.chamfer("A", [辺の上の点 (x, y, z), …], 0.5)`、`s.add("solid.fillet", body="A", radius="0.5", edges=[[x, y, z], …])`。

## 癖

- 面がぴったり重なる足し算・引き算は、遅いか、失敗します。足す形や削る形は、相手に 0.5 mm 重ねてください。
- 丸めの面が、ほかの面と同じ位置で接すると、STL に欠陥が出ます。0.2 mm 離してください。
- 傾きを付けた押し出し（`taper`）は、多角形の輪郭だけです。
- 円柱で削るのは、箱で削る前にしてください。
- 1回の実行は、数分以内に収めてください。姿勢ごとの干渉の判定は、1姿勢ずつ別の実行にできます。
