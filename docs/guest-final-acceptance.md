# SP Colle 最終調整・受入試験報告

ヘッダー配色はその後、白背景・濃色文字に調整しました。最新のヘッダー仕様と比較画像・検証については [ヘッダー可読性改善](header-readability.md) を参照してください。下記の色付きヘッダーに関する記述・測定値は調整前の記録です。

## 判定

2026年12月5日。ブランチは `feat/guest-acquisition-flow` のまま。LPのグループ選択とグループ連動テーマを実装し、ローカルで実施可能な受入試験を完了した。

**開発担当者の判断は「本番デプロイ保留」**。テスト専用Firebase・GA4・ステージングが未用意であることをユーザーに確認済み。実メール認証、実R2、GA4受信、実機の必須確認が残るため、正式受入・デプロイ可能とは判断しない。本番接続・本番データ変更・push・mainマージ・本番反映は一切実施していない。

## 1. LPの選択導線

以前の上下CTAは `/add/nogizaka` 固定だった。現在は両方とも既存Bootstrapモーダル `#start-groups` を開く。既存LPの `.db-group-links` コンポーネントを再利用して、乃木坂46 → `/add/nogizaka`、櫻坂46 → `/add/sakurazaka`、日向坂46 → `/add/hinatazaka` を明示選択する。初期グループを自動選択しない。

LP全体は共通ブランド色を維持し、選択カードだけに各グループの指定色を使用。大規模なページ追加や配置変更は行っていない。`lp_cta_click` はグループを選んだ時に発火し、`group` と元のCTA位置 `cta_type=hero|footer` を送る。モーダルを開いただけではグループ未定のイベントを重ねない。

## 2. グループテーマの管理方式

指定色 `nogizaka=#8b72ac`、`sakurazaka=#ba778d`、`hinatazaka=#4586a5` は変更していない。既存 `--sc-group` と `[data-value]` の定義を維持し、`static/css/group-theme.css` でページ全体へ継承する。

共通トークンは `--sc-group`、`--sc-group-strong`、`--sc-group-rgb`、`--sc-group-hover`、`--sc-group-active`、`--sc-group-soft`、`--sc-group-surface`、`--sc-group-border`、`--sc-group-on`、`--sc-group-focus`。既存の `--sc-primary`、`--sc-hover`、`--sc-tint`、`--sc-bg`、`--sc-soft`、`--sc-border`、Bootstrapのprimary RGBに接続する。色の派生値を明示定義し、`color-mix()` は使用しない。明暗テーマとも対応する。

Jinjaの共通レイアウトで、ルートの `group_key` を最優先にbodyの `data-group` を決める。カタログは取得済みgroupも利用する。アカウントの既定グループはページテーマの根拠にしない。SSRでbodyを出力するので、初回表示にJavaScriptで色を後付けする必要はない。グループを持つ共有URLの非公開案内でもURLのテーマを維持する。

対象は所持一覧、追加、公開カタログ、衣装詳細、コンプ・統計、未所持、希望リスト、トレード、QR、公開共有、未ログイン案内と認証要求モーダル。ヘッダー、サイドバー、モバイルナビ、極淡色背景、カード枠、主要ボタン、選択、TomSelect、フォーカス、タブ、ページネーション、プログレス、数値、確認リストに継承する。レイアウト・ナビゲーション構造は維持。

LP、グループ選択前のカタログ、利用規約、プライバシー、管理画面、ログイン・登録はグループが不明なら共通テーマ。認証画面にグループを推測して適用しない。エラー・削除・警告・成功・トレード状態はグループ色に置き換えない。既存のsuccessクラスを使う意味付き操作は緑系で維持し、通常の生写真追加ボタンはprimaryとしてグループ色を適用する。

### コントラスト

Chrome/WebKit、3グループ、明暗、2幅で、実計算スタイルの本文・補助文・ヘッダー・主要ボタン・リンクの文字/背景を確認。確認した組み合わせの最低値は **4.69:1**。ヘッダーは指定の基本色を背景に使い、白文字を強制せず暗色文字にする。乃木坂の文字色は `#0d0b10`、日向坂は `#081218`、櫻坂は `#21131b`。リンクやボタンには濃色/明色の派生値を使う。TomSelectのプレースホルダーも不透明で表示する。

フォーカス線と選択下線・ラベルを維持し、グループ名も残す。削除・警告・成功の計算色がグループ間で変わらないことも検査した。これは列挙したスタイルの検査であり、アプリ全体のWCAG認証や実機・支援技術による全面監査を済ませた意味ではない。

## 3. 確認リストと既存操作への影響

確認リストは任意。認証済みユーザーが利用しなければ、既存のメンバー・衣装・種類・枚数入力 → 「追加」1回で保存・一覧復帰できる。追加の確認画面や認証を強制しない。Chrome/WebKitの390px/1440pxで確認した。実物画像付き単独追加は既存の画像処理とR2呼び出しを維持する。

確認リストを使った場合だけ専用の保存ボタンを表示。異なるグループの下書きは別キーで保持し、切り替えで混在・削除しない。期限切れやアカウント不一致は破棄する。認証要求は「同じブラウザ・30分以内」と明示し、別ブラウザ/端末・期限切れでは引き継げないことを説明する。メールコールバックにも案内を表示し、認証後に有効な下書きがない場合は選び直しを促す。別ストレージのコンテキストで、この案内を確認した。

## 4. 自動試験

- unittest: **99件成功**。既存の単独追加・画像付き追加・編集削除・統計・希望・QR・トレード・アカウント・公開範囲・管理者・CSRFを含む。画像保存先と認証APIはモック。
- 体験先行フロー: ChromeとPlaywright WebKit 26.6、それぞれ390px/1440pxで成功。複数選択、枚数、キャンセル、再読み込み、認証済みセッションへの復帰、手動一括保存、希望リスト、期限切れ破棄、従来の単独追加、別ブラウザ相当の下書き欠落案内を確認。認証成立はテスト専用セッションで代用。
- テーマ: **252件のルート/モーダル確認成功**。3グループ×明暗×2幅×Chrome/WebKitで10種類の実ルートを確認し、ゲスト案内・保存時モーダルも検査。既定グループが乃木坂でもURL優先、再読み込み・履歴、3グループの下書き共存、上下CTAから各グループへの遷移、GA呼び出しのgroup/cta_typeを確認。最終結果のJS例外0、横はみ出しなし。
- 構文: JavaScriptの `node --check`、変更Pythonの構文、`git diff --check` を確認。専用のビルド・TypeScript・Lint構成はない。

ブラウザの静止画は合成データで作成し、Firebase/GA等への通信を遮断した。ブラウザ試験のSQLiteは単一接続のため並行実行保証には使わず、競合試験は別のPostgreSQLで実施した。

## 5. PostgreSQL試験

インストール済み **PostgreSQL 17.11** を用い、`%TEMP%/spcolle-postgres-acceptance-*` に新しいクラスタを初期化。127.0.0.1の一時ポートだけで起動し、合成ユーザー・合成写真だけを投入した。`.env` や既存DBサーバーは使用しない。終了時にクラスタを停止する。

成功した8項目:

1. 既存開発分の保存履歴マイグレーション `e7a4b920c631` を実適用し、ユーザー・写真・所持行を保持。
2. 同じ操作トークンの8同時リクエストで保存は1回、残り7回はリプレイ扱い。枚数も1操作分。
3. 別トークンの8同時保存で更新欠落なし、各操作の履歴と枚数が整合。
4. 別接続でユーザー行をロックすると保存要求は待機し、解放後に完了。
5. SQL flush後に意図的に失敗させ、所持枚数と保存履歴を共にロールバック。同じ操作を再試行可能。
6. 匿名集計の読み取り専用SQLがPostgreSQLで実行可能。
7. アカウント削除APIで認証側の失敗時はDB/履歴を保持・成功イベントなし、成功時は保存履歴をFK cascadeで削除。Firebase削除とファイル操作はモック。
8. マイグレーションのdown/upでアプリデータを保持。保存履歴テーブルだけが作り直される。

本番の実データ量・既存リビジョン・接続プール・R2やFirebaseとの複合障害を再現した試験ではない。DB試験だけで実認証やストレージを含む全体受入を代用しない。エラーログ中のsynthetic failure/rollbackは試験で意図的に注入したもの。

## 6. 実通信・実機の未確認事項

- 実Firebaseの新規/既存メールリンク、パスワードログイン、初回設定後復帰、リンク失効・期限切れ、メールアプリからの起動: **未実施**。テスト専用プロジェクト/アカウント/URLが未用意。モック認証と通常のセッション・復元ロジックの結果は上記に限定する。
- 実R2アップロード: **未実施**。設定済みR2のテスト専用バケットを確認できないため送信していない。画像変換・単独追加・失敗時処理はモックで回帰試験済み。
- iOS Safari、Android Chrome実機、ソフトウェアキーボード、OSメールアプリ、カメラ/実QR: **未確認**。Windows Chrome/WebKitの狭幅・モーダルスクロール・履歴検査を実機済みと扱わない。
- GA4への実送信/受信: **未実施**。専用測定ID/プロパティがない。既存本番IDをテストで有効にしていない。

## 7. GA4の検査範囲と残りの手順

`lp_cta_click`、`guest_start`、`guest_photo_select`、`auth_required`、`sign_up_start`、`sign_up`、`login`、`guest_resume`、`first_photo_added`、`photo_added`、`account_deleted` の実装は維持。今回LP選択イベントにgroupを追加した。ブラウザのgtag呼び出し/サーバーのイベントキューで、復元・保存、登録成功、セッション再確認でのlogin重複抑止、初回保存の再計測防止、失敗時の成功イベント抑止を試験した。メール送信開始はコード経路の確認であり、実メールSDKと組み合わせた発火は未確認。

イベントパラメータは既存の許可リストのみ。メール、氏名、DBユーザーID、メモ、Firebase一時コードをカスタムイベントに渡していない。メールコールバックのpage_location/page_referrerから一時コードを除く処理も維持する。GAが受信したペイロードや拡張計測の実挙動は未確認。

正式リリース前に専用Firebase・R2・GA4プロパティを用意し、別ホストのステージングで本番IDを使わずに検証する。現在のコードは本番ホスト以外でGAスクリプトを読み込まないため、テスト用設定を明示した検証ビルドが必要。`debug_mode` を本番IDに付けるだけで集計除外されたと考えない。

上記が終わり、別途リリース承認を得た後の初動確認は、実ユーザーによる通常利用のイベントをRealtime/DebugViewとブラウザNetworkで照合する。LPの選択group、認証・保存の成功時だけの発火、1操作1回、初回マーカー、クエリに認証コード/PIIがないことを確認。実ユーザーの通常利用を確認する目的で、本番にテストアカウントの作成・削除や偽イベントを投入しない。欠落・重複・PIIを見つけた場合は計測/新導線を止めて調査し、安易に全イベントをキーイベントへ変更しない。

GAの追加定義・キーイベント設定と公式手順は [前回報告のGA設定手順](guest-acquisition-flow.md) を参照。管理画面側の変更は未実施。

## 8. 事業分析用データ

[匿名集計方法の調査報告](business-metrics-readonly.md) と [読み取り専用SQL案](../tools/business_metrics_readonly.sql) を追加。現存ユーザー数、現在の初期設定完了・所持/0枚、枚数分布・平均・中央値、正の所持に基づくグループ人数、希望利用、現存募集・取引の集計が可能。

`users` には登録日時・最終利用日時・退会履歴がないため、過去の累計登録、日次/月次新規、正確な最終ログイン、累計退会は算出できない。2026年4月18日以降の期間条件を付けられる募集/取引と、期間条件を付けられない現在値を分けた。実測値は抽出していない。新規分析テーブル・スキーマ変更は行っていない。小セルの抑制と補完推測のチェックを提案し、識別子を成果物に出さない。

## 9. 比較画像・証跡

保存先は `%TEMP%/spcolle-final-review/`。

- `lp-390/1440-before.png` と `lp-390/1440-after.png`。
- `lp-group-picker-390/1440.png`。
- `index-<group>-390/1440-before/after.png`、`add-<group>-390/1440-before/after.png`。3グループ・2幅。
- `modal-<group>-390/1440.png`。
- `comparison-index-390/1440.png`、`comparison-add-390/1440.png`、`comparison.html`。同じ合成データ・画面構成を3グループ横並びで比較。
- `theme-results.json`: 252確認とコントラストの実測記録。別途 `%TEMP%/spcolle-guest-review/` と `spcolle-guest-review-webkit/` のresults.json、PostgreSQL専用一時ディレクトリのresults.json。

beforeは今回着手時の未コミット成果を `%TEMP%/spcolle-final-baseline-c65wcgcs/` に保全して描画したもので、本番画面ではない。前回からの変更を消すためにgit reset/restore等は使っていない。既存 `.pyc` は着手時のSHA256と一致することを確認した。

## 10. 今回追加・変更したファイル

- UI: `templates/lp.html`、`templates/_lp_group_picker.html`、`templates/_auth_required.html`、`templates/finish-login.html`、`templates/add.html`、`templates/want/add.html`、`templates/base.html`、`templates/base_public.html`。
- テーマ/復帰: `static/css/style.css`、`static/css/group-theme.css`、`static/js/guest-flow.js`、`routes/auth.py`。
- 検証: `tests/check_group_theme_browser.py`、`tests/check_postgres_acceptance.py`、`tests/check_guest_browser.py`、`tests/test_guest_flow.py`、`tests/test_trade_marketplace.py`、`tests/README.md`。
- 分析/報告: `tools/business_metrics_readonly.sql`、`docs/business-metrics-readonly.md`、`docs/guest-final-acceptance.md`、`docs/guest-acquisition-flow.md`。

今回の追加指示でモデル・マイグレーション・認証方式・権限・本番設定は追加変更していない。前回開発分の履歴マイグレーションは引き続き本番未適用。

## 11. 再現と反映・ロールバック

```powershell
& myenv/Scripts/python.exe -B -X utf8 -m unittest discover -s tests -p 'test_*.py'
& myenv/Scripts/python.exe -B -X utf8 tests/check_guest_browser.py
& myenv/Scripts/python.exe -B -X utf8 tests/check_guest_browser.py --engine webkit
& myenv/Scripts/python.exe -B -X utf8 tests/check_group_theme_browser.py --baseline "$env:TEMP/spcolle-final-baseline-c65wcgcs"
& myenv/Scripts/python.exe -B -X utf8 tests/check_postgres_acceptance.py
node --check static/js/guest-flow.js
```

Chromeは既存のWindowsインストール、WebKitはPlaywrightを使用。PostgreSQL試験は既存バイナリ `C:/Program Files/PostgreSQL/17/bin` を使い、その都度新しい一時クラスタを作る。既存DBのDSNを渡す機能はない。

反映は、未確認の必須試験を専用環境で実施 → PMの正式受入・マージ/push/本番反映承認 → 本番バックアップとリビジョン確認 → 既存開発分の `db upgrade e7a4b920c631` → 新コード起動、の順にする。今回のテーマ/CTA部分に新しいDDLはない。承認前に実行しない。

ロールバックは直前の安定コードへ戻し、既存データを保持する。追加テーマCSSは旧テンプレートでは参照されない。保存履歴テーブルは旧コードに無害なので残すことを優先。履歴を消すdown migrationは別途承認・バックアップ後のみ行い、再導入時の初回計測やリプレイ防止への影響を確認する。詳細な前回手順も [開発報告](guest-acquisition-flow.md) に記載した。
