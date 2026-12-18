# CAD の道具の使い方（SolidCraft 0.21 を Python から動かす）

規格の話ではなく、CAD の使い方です。SolidCraft は無料で、https://solidcraft.io/ から手に入ります。`check/sc.py` が命令を JSON に書いて、`solidcraft-cli` で実行します。`solidcraft-cli` が見つからないときは、環境変数 `SOLIDCRAFT_CLI` にその場所を入れてください。動く見本は `tools/example.py` です（先に読んで、1回動かしてください。`my_modules/_example/` に結果が出ます。読み終えたら、このフォルダは消してかまいません）。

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
s.turn(["A"], point, direction, angle)                      # 任意の点を通る軸まわりに回す（度。direction の向きに右ねじ）
s.color(["A"], "#26272b")
s.export(path, ["A"], fmt="stl")                            # "step" も同じ
ok, res, err = sc.run(s.write("x.json"), save="x.solidcraft", json_out="out.json")
```

- 座標はどの命令でもどの物体でも、モジュール座標（設計全体の座標）です。
- `res` は、命令ごとの結果のリストです（命令の順）。失敗すると `ok` が False で、`err` に理由が入ります。
- 読みたい結果の位置は、その命令を足す直前に `n = len(s.cmds)` で覚えて、`res[n]` で読みます。`s.move` と `s.turn` は、命令を2つ足すことがあります（下の「読み込んだ物体を動かす」）。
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
- 物体の名前は、STEP の中の名前のままです（`PORT_BLANK`、`ROTOR`、`CAP`、`LOCK_KEY` など）。`name` は、読み込んだまとまりに付く名前で、物体の名前にはなりません。
- 同じ名前の物体がすでにあると、あとから読んだ物体は `PORT_BLANK (2)` のような名前になります。同じ STEP を2回読んだときも、別の STEP に同じ名前があるときも同じです（例：`journal_bar.step` と `bearing_reference.step` には、どちらにも `JOURNAL_BAR` があります）。前の物体を消すか、名前を変えたあとなら、` (2)` は付きません。
- 名前を変える：`s.add("body.rename", body="SHAFT_END", name="SHAFT")`
- 要らない物体を消す：`s.add("solid.remove", bodies=["JOURNAL_BAR", "JOURNAL_RING"])`。STEP の中の一部だけを使うときは、読み込んでから、要らないものを消します。

### 読み込んだ物体を動かす

- 読み込んだ物体も、`s.move` と `s.turn` でモジュール座標のまま動かせます。作った物体と一緒に1回の呼び出しで回してかまいません。
- SolidCraft は、`matrix` を付けて読み込んだ物体を、その置き方の座標で動かします（−X を向くポートに置いた回転体を +X まわりに回すと、逆に回ります。Y＝0 から外れた所に置いた部品は、軸から外れます）。`sc.py` の `move` と `turn` は、動かす前に物体を設計のいちばん上の階層へ移して、これを避けています（`s.to_root(名前のリスト)`。物体の位置は変わりません。初めて動かす物体があると、命令が1つ増えます）。
- `s.add("solid.move", …)` を自分で書くと、この手当てが入りません。`s.move` か `s.turn` を使ってください。
- 回したあとの確かめ方：回転体と角棒を一緒に回して、干渉が出ないこと（`tools/example.py` がこの形です）。

## 検査

```python
s.add("inspect.interference", bodies=[...])     # → {"interferences": [{"a", "b", "volume_mm3"}], "unchecked": [...]}
s.add("inspect.compare", a="REF", b="ENV", tolerance=0.03)   # → {"identical", "verdict", "regions", "deviation"}
s.add("inspect.measure", bodies=["A"])          # → {"bodies": [{"name", "volume_mm3", "bbox": {"min", "max"}, "center_of_mass"}]}
```

- `unchecked` に組が出たら、その組は判定できていません。干渉なしと数えないでください。
- `inspect.interference` は、渡した物体のすべての組を調べます。調べなくてよい組（重なっていて正しい組など）があるときは、呼び出しを分けます。2つの物体だけを渡せば、その1組だけを調べます。
- 時間の上限は `budget_s` で決めます（秒。書かなければ 240）。上限までに終わらなかった組は `unchecked` に入ります。例：`s.add("inspect.interference", bodies=[...], budget_s=60)`
- 実物の歯車のような細かい形どうしは、判定に時間がかかります。歯を包む回転体で代えます（`AI用ルール.md` の9章）。
- 面の丸め・面取り：`s.chamfer("A", [辺の上の点 (x, y, z), …], 0.5)`、`s.add("solid.fillet", body="A", radius="0.5", edges=[[x, y, z], …])`。

## 癖

- 面がぴったり重なる足し算・引き算は、遅いか、失敗します。足す形や削る形は、相手に 0.5 mm 重ねてください。
- 丸めの面が、ほかの面と同じ位置で接すると、STL に欠陥が出ます。0.2 mm 離してください。
- 傾きを付けた押し出し（`taper`）は、多角形の輪郭だけです。
- 円柱で削るのは、箱で削る前にしてください。
- 共通部分（`"intersect"`）が空になると、その命令が失敗して、実行の全体が止まります。重なっているか分からないときは、先に `inspect.interference` で確かめます。
- 1回の実行は、数分以内に収めてください。姿勢ごとの干渉の判定は、1姿勢ずつ別の実行にできます。
- 保存した設計を読み込んで続ける実行は、毎回、読み込みに時間がかかります（部品の多い設計で 25〜30 秒）。姿勢が多いときは、別々の実行を同時に動かしてかまいません（試したのは同時に 6 つまで）。
- 作業用のファイルは作業フォルダの中に置きます。`check/check_module.py` も、作業用のファイルを `module.step` と同じフォルダに作り、終わると消します。
- 日本語を含むプログラムは、ファイルに保存してから `python ファイル名` で動かします。Windows では、`python -` に標準入力から渡すと、文字が化けて失敗することがあります。
