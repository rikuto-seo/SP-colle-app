# ヘッダー可読性改善

作業ブランチは `feat/guest-acquisition-flow`。着手時の未コミット成果を保持したまま、グループ別ページのヘッダー配色だけを調整した。

## 変更内容

- ヘッダー背景を白 `#fff` に変更。明暗どちらのページテーマでも、ヘッダーは白と濃色文字で表示する。
- サービス名・メニューアイコンは既存の濃色 `#222226`、グループ名・補助文は `#44444c` を使用。
- グループの指定色はヘッダー下線、グループ名左のドット、メニューボタンの枠線に維持。
- 下線は既存1pxのborderと内側2pxのアクセントで表示。ヘッダーの高さ・余白・配置は変更しない。
- ページ背景、サイドバー、見出し、主要ボタン、下部ナビゲーションなど、ヘッダー以外のグループテーマは変更しない。
- メニューのホバーは明るい無彩色、フォーカスは濃色で表示。グループ名の文字を淡色にしない。

## 検証

`tests/check_header_browser.py` で、3グループ・390px/1440px・Windows Chrome/Playwright WebKitを確認。認証済みの追加/所持一覧は明暗テーマ、未ログイン案内とLP選択後の追加画面は未認証状態で確認する。メニューボタンでサイドバーを開閉できることも検査する。

72件の表示確認が成功し、JS例外は0件。白背景、グループ色の下線・ドット・メニュー枠、横はみ出しがないことを実計算スタイルで確認した。サービス名・グループ名・メニューアイコンの対背景コントラスト最低値は9.65:1。変更前後のヘッダー高さとページ背景/primaryトークンの一致も確認した。

既存の自動テスト99件は成功。実機iOS Safari/Android Chromeの確認ではなく、デスクトップブラウザとWebKitエンジンによる確認である。本番接続、push、マージ、デプロイは行っていない。

画像・比較ページと実測結果は `%TEMP%/spcolle-header-review/` の `comparison.html`、`results.json`、`add/index-<group>-390/1440-before/after.png` に保存。画像はテスト専用の合成データで、本番のユーザー情報を含まない。

## 変更ファイル

- `static/css/group-theme.css`: ヘッダーの配色とアクセント。
- `tests/check_group_theme_browser.py`: 色塗りヘッダーを前提にした検証を、白背景とグループ下線の検証に更新。
- `tests/check_header_browser.py`: 今回の対象に絞った比較・表示・メニュー操作の検証。
- `docs/header-readability.md`、`docs/guest-final-acceptance.md`、`tests/README.md`: 最新仕様と検証手順。

着手時のCSSは `%TEMP%/spcolle-header-baseline-bdy056qj/group-theme.css` に保全。既存の変更済みbytecode12件も着手時のSHA256と一致することを確認した。認証・保存・DBスキーマは変更していない。

```powershell
& myenv/Scripts/python.exe -B -X utf8 tests/check_header_browser.py --baseline "$env:TEMP/spcolle-header-baseline-bdy056qj/group-theme.css"
& myenv/Scripts/python.exe -B -X utf8 -m unittest discover -s tests -p 'test_*.py'
```

本番反映の保留条件は前回と同じ。取り消す場合はヘッダーのCSSブロックだけを今回の着手時の内容へ戻せる。データ操作やマイグレーションは不要。
