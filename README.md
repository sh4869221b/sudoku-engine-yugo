# Sudoku Engine Yugo

9×9 数独を解く、標準ライブラリだけの Yugo CLI です。別プロジェクトの [Sudoku Engine Bend](https://github.com/sh4869221b/sudoku-engine-bend) を仕様比較の基準とし、7 コマンドを Yugo で実装しました。

## ビルドと実行

Debian 13 x86-64 では、システムに既存の `curl`、`dpkg-deb`、`python3` と LLVM の実行時依存ライブラリがあれば、ツールをプロジェクト内だけに展開できます。

```sh
bash tools/bootstrap-linux.sh
bash tools/verify.sh
```

CachyOS など他の環境では、公式 [Yugo v0.1.0](https://github.com/serjective/yugo/releases/tag/v0.1.0)、LLVM/LLD 22.1 系、Z3 4.15.4、および Python 3.10 以上を用意します。`yugoc` と `z3` を PATH に入れ、必要なら `YUGO_LINKER=/path/to/ld.lld` を指定して `bash tools/verify.sh` を実行します。検証環境は Linux x86-64、LLVM/LLD 22.1.8 です。生成された Linux バイナリは静的リンクされ、実行だけなら Yugo、LLVM、Z3 は不要です。

```sh
./build/debug/sudoku_engine_yugo solve 530070000600195000098000060800060003400803001700020006060000280000419005000080079
./build/debug/sudoku_engine_yugo generate --seed 42 --clues 32 --symmetry
```

| コマンド | 動作 |
| --- | --- |
| `solve <盤面>` | 解を1件返す |
| `check <盤面>` | 形式、行・列・ブロックの重複を検査する |
| `count <盤面>` | 解の数を0、1、2以上に分類する |
| `rate <盤面>` | 裸のシングル、隠れシングル、ロック候補、裸のペアを順に適用して難度を評価する |
| `generate` | seed 指定で一意解の盤面を生成する。ヒント数・難度プリセット・単独／対称ペア最小化に対応 |
| `batch <ファイル> <solve\|check\|count\|rate>` | 空行・コメントを飛ばし、物理行番号付きで順に処理する |
| `bench <ファイル>` または `bench --generate N` | 1スレッドで解決と解の検査を計測する |

引数に使う盤面は空白なしの81文字で、`0` と `.` が空欄です。ファイルは16 MiBまでの通常ファイルです。初版の引数なし標準入力モードも残しています。このモードだけは空白を許容し、一意解を9行で表示します。

## 形式検証と比較

[証明範囲](docs/VERIFICATION.md)と[Bend版との機能・性能比較](docs/BEND-COMPARISON.md)を参照してください。7コマンドが揃うことと、Bend版の証明・内部挙動・並列性能をすべて再現することは別です。
