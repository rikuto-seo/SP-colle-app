# SP Colle 体験先行導線 開発報告

この文書は最初の提出時点の記録です。LPの固定グループ導線はその後修正しました。現在の仕様・受入結果・デプロイ判断は [最終調整・受入試験報告](guest-final-acceptance.md) を参照してください。

## 作業基準と実装範囲

- 指示日: 2026年12月5日。作業ブランチ: `feat/guest-acquisition-flow`。
- 開始コミット: `e0b594933c4ca0d6cb9a3562bdf707114e138689` (`Fix photo type normalization mappings`)。
- 開始時の未コミット変更: `services/__pycache__/type_normalizer.cpython-313.pyc`。既存変更として保持し、今回の実装から除外した。
- 本番データの読み書き、Firebase管理設定の変更、マイグレーション適用、本番デプロイ、push、mainへのマージは実施していない。

## Phase 1 調査結果

アプリはFlask/Jinjaによるサーバーレンダリング。SPAではない。Firebase Authenticationのメールリンク・メール/パスワード認証をFirebase Admin SDKで検証し、Flask-Loginのセッションを作成する。アプリデータはSQLAlchemy/PostgreSQL、実物画像は主にCloudflare R2に保存する。リポジトリにFirestore/Storage Security RulesやCloud Functionsの定義はなく、今回のカタログ表示・所持データ保存経路でもFirestoreを使っていない。Firebase Security Rulesを公開する変更は不要。

生写真DB `/explore`、公開募集、所有者が公開した所持・希望リストはすでに公開されていた。追加画面、公開カタログの選択候補API、個人ページはログイン必須だった。所持・希望・取引のサーバー側所有者チェック、管理者Blueprintの `current_user.id == 1` 判定、CSRFを維持した。

全ルート93定義の変更前後と認証方式は [guest-route-access.md](guest-route-access.md) に記録した。未使用の `views.py` は `app.py` から登録されていない。staticは公開。個人ページは表示用ルートと個人JSON APIを分け、後者を引き続き認証必須にしている。

## ルーティングと利用仕様

- `/`: 以前は未ログインで `/login` へ移動。変更後はLPを直接表示。ログイン済みは従来どおり初回設定または既定グループの所持一覧へ進む。サーバーセッションで分岐するため、クライアント認証待ちによるちらつきはない。
- `/lp`: 従来のLP URLを維持。
- `/add/<group_key>`、`/want/<group_key>/add`: GETを公開。選択、枚数入力、確認は可能。POSTは引き続きサーバーで認証必須。JavaScriptを無効化・迂回しても未認証保存は401になる。
- `/get_members`、`/get_costumes`、`/get_types`、`/want/get_types`: カタログ情報のみ公開。`/get_owned_*`、写真詳細・変更・画像APIは公開していない。
- `/index/<group_key>`、`/stats/<group_key>`、`/missing/<group_key>`、`/want/<group_key>`: 未ログインは既存のページ枠とナビゲーションに案内カードを表示。所持数0や架空の統計を表示しない。ログイン済みの空状態は従来表示。
- `/explore`配下、公開共有URL、公開募集URL: 直接アクセスを維持し、LPを強制経由させない。
- 募集作成・変更・応募、取引、個人用QR、照合、マイページ、設定、管理は従来の認証・権限チェックを維持。非公開募集や取引は公開しない。公開画面のボタンから認証画面に進む操作は既存方式を維持し、安全な復帰先に対応した。

ゲストにも既存のサイドバー・モバイルナビゲーションを表示する。サイドバーの個人プロフィールはログイン・登録リンクに切り替える。管理メニューは従来どおり管理者だけに表示。ゲストのグループ切り替えは個人設定を書き換えず、対象グループの追加画面を開く。

## 生写真追加と認証後の復帰

既存のTomSelectによるメンバー・衣装・種類の選択UIと単独追加機能を維持し、「確認リストに追加（複数選択）」を追加。同じメンバー・衣装・種類を選び直した場合は、その行の枚数を更新する。最大50種類、1行1～100,000枚。既存の単独追加も正の枚数をサーバーで検証する。

未ログインで保存を押すと、既存のBootstrapモーダルを使用して登録、ログイン、キャンセルを案内する。キャンセルは現在の選択を維持。認証画面でエラーになっても下書きを削除しない。認証開始から30分以内の同一ブラウザのメールリンク、新しいタブ、再読み込みにも対応する。

認証後は `/auth/continue` がサーバーセッションの復帰先を消費して元の画面へ戻す。ユーザー名未設定なら先に従来の初回登録画面へ進む。メールリンクにも `next` を渡す。同一オリジンの許可されたアプリ内パスだけを採用し、外部URL、`//`、バックスラッシュ、制御文字などを拒否する。リクエスト中のトークンをURLとして信頼する処理は追加していない。

復帰後に選択内容を表示して、ユーザーが再度保存ボタンを押すまで書き込まない。確認リストをまとめて保存する新規POST `/add/<group_key>/batch` は、写真の存在、グループ、候補の一意性、枚数、配列の長さを検証してからトランザクションで保存する。曖昧な同名候補は409で拒否する。希望リストの通常追加・無限回収も選択を復元し、保存は手動。

## 一時データと二重保存防止

- 一時データは `localStorage` の `spcolle-draft-v1:<collection|wishlist>:<group>` に保持。バージョン、画面パス、グループ別キー、期限、メンバー・衣装・種類・枚数、確認リスト、無限回収のメンバーを保存する。
- 認証情報、メール、メモ、実物画像は下書きに含めない。復元を認証済みユーザーに確定した後は内部ユーザーIDに紐づけ、別アカウントでは破棄する。このIDをGA4には送らない。
- 期限は最後に編集・認証復帰した時点から30分。読み取り時に期限と形式を検証。期限切れ・不正な値・別アカウントは破棄。期限後の物理削除は次回対象画面を開いた際に行う。専用ゲストコレクションを永続化する機能ではない。
- 保存成功時に対象下書きを削除。失敗時は維持する。ストレージ利用不可なら引き継ぎできると誤案内せず、認証遷移を止めて案内する。
- 実物画像・メモ・入手日は認証をまたいで引き継がない。確認リストはカタログの選択と枚数が対象。実物画像は従来の単独追加で登録できる。
- 認証済み画面に30分有効の署名付き操作トークンを発行。サーバーでアカウントと期限を検証する。画面を開いた後に別アカウントに切り替えると409となる。
- `photo_save_receipts` を追加する小規模なマイグレーションを用意した。ユーザーIDと操作キーの複合主キーを持ち、保存と同一トランザクションで記録する。既存のユーザー行ロックと併用して同じ操作の再送を無害化する。既存クライアントによる操作トークンなしの単独POSTは互換性のため従来動作を維持する。
- `first-photo` 履歴で初回保存イベントの再送を抑止。所持写真を後で全削除しても初回扱いに戻さない。導入前にすべて削除した既存ユーザーの過去保存履歴は既存DBから復元できないため、導入後の初回が初回保存として計測される制約がある。

## LPの変更前後

既存の色、レイアウト、ロゴ、セクションを維持。以前は主CTAが `/register` だったが、変更後は「無料ではじめる」で `/add/nogizaka` を開く。機能の核である選択と枚数入力をすぐ試せ、保存時認証へ自然につながる既存画面であるため選定した。グループは既存メニューから変更できる。新しいホーム画面は作っていない。

検索、ログイン、無料アカウント登録のサブ導線を残し、「登録なしで試せる」「保存・交換には無料アカウントが必要」を明記した。DB、所持管理、コンプ・未所持、希望リスト、QR・トレード、無料という既存説明を維持した。

画面画像は `%TEMP%/spcolle-guest-review/` に生成。`lp-before/after-390/1440.png`、`add-before-390/1440.png`、`add-restored-390/1440.png`、`auth-required-390/1440.png` を参照。before画像は開始コミットのLP・追加テンプレートを、現在の共通枠と合成データで描画した比較用画像であり、本番画面の取得ではない。

## GA4イベント仕様

既存は両共通レイアウトの `G-T328YZ27CL` のpage_view計測のみ。新規イベントとの名前の衝突はコード上ではなかった。管理画面の独自イベント設定は未確認。

- `lp_cta_click`: LP上部・下部の主要CTAクリック。`cta_type` にhero/footer、`entry_point` にlp。
- `guest_start`: 未認証のアプリ公開画面を開いた時。`sessionStorage`によりタブセッション内1回。認証画面・LPだけの訪問では発火しない。
- `guest_photo_select`: 未認証で写真種類を選択した時。確認リストへの追加では重ねて発火しない。
- `auth_required`: 保存操作で認証モーダルを表示した時。同じ開いているモーダルへの重ね押しでは発火しない。キャンセル後の再試行は別の操作として計測。
- `sign_up_start`: 登録用メールリンク送信を開始した時。ページ表示だけでは発火しない。
- `sign_up`: 検証済みユーザーの初回ユーザー名設定をDBに保存できた時。メール送信やコールバックページの表示だけでは発火しない。
- `login`: Firebaseトークンを検証し、既存の設定済みユーザーの新しいFlaskログインセッションを確立できた時。同一セッションの `/api/me` 再確認では発火しない。
- `guest_resume`: 下書きの選択UI復元に成功し、ゲスト下書きを認証済みユーザーに紐づけた時。復帰後の再読み込みでは繰り返さない。
- `photo_added`: 単独または一括の所持保存コミットが成功した時。一括は操作1回につき1イベントで、`photo_count` は追加枚数合計。
- `first_photo_added`: 履歴なし・既存所持データなしのユーザーによる最初の成功保存。上記と同時発火。
- `account_deleted`: DB削除コミットが成功し、ログアウトした時。

必要に応じて `auth_status`、`entry_point`、`source_page`、`target_feature`、`action_type`、`group`、`photo_count`、`cta_type` のみを送る。氏名・メール・ユーザーID・写真メモは送らない。Firebaseメールリンクの一時コードがpage_location/page_referrerに含まれないように除去する。既存の同意UIや同意状態は変更していない。

サーバーの成功イベントは署名付きFlaskセッションに一時キューし、次のHTMLレスポンスで一度取り出す。失敗・リプレイでは成功キューを追加しない。ブラウザ離脱、広告ブロック、通信失敗時のGA到達を保証する方式ではない。キューは10件を上限とする。GAスクリプトは `spcolle.com` かつ非TESTING・非DEBUGの場合だけ読み込み、ローカル・別ホストのステージングを本番集計から除外する。

### 管理画面での設定（未実施）

編集者以上の権限で対象プロパティを選び、管理 → データの表示 → イベントで `first_photo_added` をキーイベントに設定する。`sign_up`、`photo_added` は補助指標として必要に応じて設定する。GA管理画面側に同名のイベント生成・変更ルールがある場合は先に重複を確認する。[Google公式手順](https://support.google.com/analytics/answer/13128484)

管理 → データの表示 → カスタム定義で、上記文字列パラメータをイベントスコープのカスタムディメンションとして登録する。`photo_count` は必要に応じてカスタム指標にする。[カスタム定義の概要](https://support.google.com/analytics/answer/14240153)、[イベントスコープ定義](https://support.google.com/analytics/answer/14239696)、[カスタム指標](https://support.google.com/analytics/answer/14239619)

探索のファネルは `guest_start → guest_photo_select → auth_required → sign_up_start → sign_up → guest_resume → first_photo_added` を基本とし、既存アカウントのlogin経路も別に見る。LP利用開始率、登録率、初回保存率はイベント数だけでなくユーザー数でも評価する。7日・30日再訪はGAのコホート/リテンションを利用し、X/Googleは既存の参照元・メディアで分ける。同一ブラウザ以外のメール認証や同意拒否によりファネルが途切れる可能性がある。

## SEO・負荷・セキュリティ

公開カタログは引き続きサーバーが本文をHTMLとして返し、直接アクセス可能。既存タイトル、OGP、LPのdescription、公開範囲を維持し、公開共通レイアウトにcanonicalを追加した。LPの `/` と `/lp` は `/` をcanonicalにする。カタログはパスとページ番号をcanonicalにし、フィルタの重複URLをまとめる。

リポジトリにrobots.txt、sitemap.xml、検索用のnoindex運用は見つからなかった。今回そのSEO基盤は新設していない。公開カタログのdescription拡充、sitemap、認証ページ・個人ページのnoindexは追加提案。ホスティング側のrobots/検索エンジン登録状況と本番HTMLは未検証。

Security Rulesは変更なし。Firebase Anonymous Authは導入しない。公開対象はSQLカタログの候補取得と画面だけで、個人クエリや保存・削除・照合・管理者チェックはサーバーで維持。既存のCSRF・所有者・公開設定チェックを緩めていない。ゲスト用にユーザーを自動作成する処理もない。

公開カタログの既存ページネーション30件は維持。未認証の候補APIと追加画面の利用によりSQL読み取り・Webリクエストは増える。通常のカタログ閲覧でFirebase Auth/Firestore読取やR2アップロードは発生しない。保存履歴の小さなSQL書き込みが追加される。実トラフィックの負荷・費用は未測定。必要なら既存のエッジ/プロキシでレート制限し、署名トークンの期限を十分に超えた操作履歴だけを定期削除する案を検討する。`first-photo` 履歴は削除しない。

## 検証と未検証事項

- Python unittest全体: 認証失敗シナリオを含む97件成功。
- `tests/test_guest_flow.py`: 公開入口、個人案内、未認証書き込み・個人API拒否、Firebaseをモックした登録復帰、アカウント切替、二重保存、期限切れ、失敗時ロールバック、初回イベント、CSRF、復帰先検証、マイグレーション往復。
- `tests/check_guest_browser.py`: Chromeの390px/1440pxでLP導線、メンバー・衣装・種類・枚数、複数選択、モーダル、キャンセル、再読み込み、認証後復元、手動一括保存、希望リスト復元・保存、期限切れ下書き破棄、横はみ出し・JS例外なしを確認。Firebase/GAのネットワーク通信を遮断し、認証成立はテスト専用セッションで代用。
- 既存の所持追加・画像・希望リスト・統計・QR・トレード・管理者・無料化テストも全体実行に含む。
- 画面画像を目視確認。JavaScript構文と変更したPython14ファイルの構文も確認済み。ビルド工程・TypeScript・Lint設定はこのリポジトリにない。
- 実Firebaseのメール送信、メールリンク有効期限、実アカウントの登録/ログイン/削除、GA DebugViewへの到達、R2実アップロード、本番PostgreSQLでの同時実行、実スマートフォン端末・Safari、実費用は未検証。SQLiteではPostgreSQLの行ロックを再現しないため、ステージングでの同時リクエスト受入確認が必要。

実行コマンド:

```powershell
& myenv/Scripts/python.exe -B -X utf8 -m unittest discover -s tests -p 'test_*.py'
& myenv/Scripts/python.exe -B -X utf8 tests/check_guest_browser.py
node --check static/js/guest-flow.js
```

## デプロイ手順（承認後のみ）

1. 差分と受入結果を確認し、mainマージと本番反映の承認を得る。環境のDBバックアップと現在のコードリビジョンを記録する。
2. ステージングに同じコードと必要なFirebase/R2設定を用意する。テスト用DBで `python -m flask --app app db current` を確認し、`python -m flask --app app db upgrade e7a4b920c631` を実行する。
3. 実メールリンク認証、パスワードログイン、復帰、画像付き単独追加、公開・非公開URL、同時二重送信を受入確認する。ステージングは別ホストにしてGA本番送信を避ける。
4. 本番も新コードの起動より先に同マイグレーションを適用する。既存DBの開始リビジョンが親の `d8f1c3a6e902` でない場合は先行マイグレーション内容も確認する。
5. 新コードを起動し、未ログイン `/`、公開DB、ログイン済みホーム、保存、公開URLのスモーク確認を行う。GA設定・公開HTMLを確認し、エラー率・DB負荷を監視する。

## ロールバック手順

まずアプリを開始リビジョン（または実デプロイ直前の安定版）に戻す。追加テーブルは旧コードに影響しないため、初回履歴を維持して残すことを推奨する。既存のユーザー・所持データを書き戻す必要はない。機能ロールバック中もそれまでに保存された所持データは有効。

追加テーブルを削除する必要がある場合のみ、バックアップと承認を得て新コード停止後に `python -m flask --app app db downgrade d8f1c3a6e902` を実施する。この操作は保存履歴を失うため、再導入時の初回計測・再送防止に影響する。古い画面を開いたままの利用者には再読み込みを案内する。

## 変更ファイルのまとまり

- 入口・認証・個人案内: `routes/auth.py`、`routes/photo.py`、`routes/stats.py`、`want/routes.py`、`app.py`、`services/guest_flow.py`。
- 保存履歴・計測: `models.py`、`services/photo_operations.py`、`services/analytics.py`、`routes/user.py`、`migrations/versions/e7a4b920c631_photo_save_receipts.py`。
- UI・復元: `static/js/guest-flow.js`、`templates/add.html`、`templates/want/add.html`、`templates/_auth_required.html`、`templates/guest_collection.html`、`templates/_site_header.html`。
- 共通レイアウト・LP・認証画面: `templates/base.html`、`templates/base_public.html`、`templates/_analytics.html`、`templates/lp.html`、`templates/login.html`、`templates/register.html`、`templates/finish-login.html`、`templates/first-register.html`。
- 検証・報告: `tests/test_guest_flow.py`、`tests/check_guest_browser.py`、`tests/test_design_templates.py`、`tests/README.md`、本書、`docs/guest-route-access.md`。
