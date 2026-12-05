/* Temporary selections only: no credentials, private notes, files or automatic writes. */
document.addEventListener('DOMContentLoaded', () => {
  const cfg = window.spGuestConfig;
  if (!cfg) return;
  const key = `spcolle-draft-v1:${cfg.feature}:${cfg.group}`;
  let rows = [], restored = null, saving = false, storageOK = true;
  const notice = document.getElementById('draft-notice');
  const say = text => { if (notice) notice.textContent = text; else window.alert(text); };
  const track = (name, params = {}) => window.spTrack?.(name, {group: cfg.group, target_feature: cfg.feature, ...params});
  const value = id => document.getElementById(id)?.value || '';
  function selection() {
    return {member: value('member'), costume: value('costume'), photo_type: value('photo_type'), quantity: Number(value('quantity') || 1)};
  }
  function valid(row) {
    return row && ['member','costume','photo_type'].every(k => typeof row[k] === 'string' && row[k].length <= 255) &&
      Number.isInteger(row.quantity) && row.quantity >= 1 && row.quantity <= 100000;
  }
  try {
    const raw = JSON.parse(localStorage.getItem(key) || 'null');
    if (raw && raw.version === 1 && raw.path === location.pathname && raw.expires > Date.now() && raw.expires <= Date.now()+1800000 &&
        (raw.user === null || raw.user === cfg.user) && Array.isArray(raw.rows) && raw.rows.length <= 50 && raw.rows.every(valid) && valid(raw.current)) {
      restored = raw;
      rows = raw.rows;
    } else if (raw) {
      localStorage.removeItem(key);
      say('一時保存した選択内容は期限切れ、またはアカウントの変更により破棄されました。');
    }
  } catch (_) {
    try { localStorage.removeItem(key); } catch (_) { storageOK = false; }
  }
  if (cfg.authenticated && cfg.resumeExpected && !restored) {
    say('このブラウザに有効な選択内容がありません。別のブラウザ・端末や期限切れの場合は、写真を選び直してください。');
  }
  function persist() {
    // Authenticated users only keep the draft they explicitly restored; never retain their ordinary form data.
    if (cfg.authenticated && !restored) return true;
    try {
      localStorage.setItem(key, JSON.stringify({version: 1, path: location.pathname, user: cfg.user,
        expires: Date.now()+1800000, current: selection(), rows, infinite: value('infinite_member')}));
      return true;
    } catch (_) { storageOK = false; return false; }
  }
  function render() {
    const list = document.getElementById('staged-photos');
    if (!list) return;
    list.replaceChildren();
    rows.forEach((row, index) => {
      const line = document.createElement('div');
      line.className = 'd-flex gap-2 align-items-center border-bottom py-2';
      const label = document.createElement('span');
      label.textContent = `${row.member} / ${row.costume} / ${row.photo_type} × ${row.quantity}枚`;
      const remove = document.createElement('button');
      remove.type = 'button'; remove.className = 'btn btn-outline-secondary btn-sm ms-auto'; remove.textContent = '外す';
      remove.onclick = () => { rows.splice(index, 1); render(); persist(); };
      line.append(label, remove); list.append(line);
    });
    document.getElementById('save-staged').hidden = !rows.length;
    document.getElementById('add-submit-button').hidden = !!rows.length;
  }
  function stage(options = {}) {
    const row = selection();
    if (!valid(row) || !row.member || !row.costume || !row.photo_type) { say('メンバー・衣装・種類・1枚以上の枚数を選択してください。'); return false; }
    if (!options.allowImage && document.getElementById('user-photo-image')?.files?.length) {
      say('実物画像を添付する場合は、確認リストを空にして従来の「追加」をご利用ください。'); return false;
    }
    const index = rows.findIndex(item => ['member','costume','photo_type'].every(k => item[k] === row[k]));
    if (index < 0 && rows.length >= 50) { say('確認リストは50種類までです。'); return false; }
    if (index >= 0) rows[index] = row; else rows.push(row);
    render(); persist();
    say('確認リストに追加しました。内容を確認して「確認リストを保存」を押してください。実物画像は単独追加をご利用ください。');
    return true;
  }
  function requireAuth() {
    if (document.getElementById('auth-required-modal').classList.contains('show')) return;
    if (!persist() || !storageOK) {
      say('このブラウザでは選択内容を保持できません。ストレージを有効にしてから認証してください。'); return;
    }
    track('auth_required', {action_type: 'save'});
    bootstrap.Modal.getOrCreateInstance(document.getElementById('auth-required-modal')).show();
  }
  document.getElementById('stage-photo')?.addEventListener('click', () => stage());
  document.getElementById('save-staged')?.addEventListener('click', async () => {
    if (!cfg.authenticated) { requireAuth(); return; }
    if (saving || !rows.length) return;
    saving = true;
    const button = document.getElementById('save-staged'); button.disabled = true;
    try {
      const response = await fetch(`${location.pathname}/batch`, {method: 'POST', headers: {'Content-Type':'application/json'},
        body: JSON.stringify({rows, operation_token: cfg.token})});
      if (!response.ok) throw new Error('保存できませんでした。ログイン状態・選択内容を確認し、必要なら再読み込みしてください。');
      localStorage.removeItem(key);
      location.assign(`/index/${cfg.group}`);
    } catch (error) { say(error.message); button.disabled = false; saving = false; }
  });
  document.querySelectorAll('form[method="POST"], form[method="post"]').forEach(form => {
    form.addEventListener('submit', event => {
      if (!cfg.authenticated) {
        event.preventDefault(); event.stopImmediatePropagation();
        if (cfg.feature === 'collection' && !stage({allowImage:true})) return;
        requireAuth();
      } else if (restored) {
        // Delete only after confirmed success on navigation (the server provides a success marker).
        persist();
      }
      if (cfg.authenticated && rows.length) {
        event.preventDefault(); event.stopImmediatePropagation();
        say('選択内容は確認リストにあります。「確認リストを保存」を押してください。');
      }
    }, true);
  });
  for (const id of ['member','costume','photo_type','quantity','infinite_member']) {
    document.getElementById(id)?.addEventListener('change', () => {
      persist();
      if (id === 'photo_type' && !cfg.authenticated && value(id)) track('guest_photo_select', {photo_count: selection().quantity});
    });
  }
  async function restoreSelect(id, options, selected) {
    const element = document.getElementById(id);
    if (!element?.tomselect) throw new Error('選択UIの読み込みを確認して再読み込みしてください。');
    const control = element.tomselect;
    control.clear(true); control.clearOptions();
    options.forEach(item => control.addOption({value:item, text:item}));
    if (selected && !options.includes(selected)) throw new Error('選択した候補が変更されました。選び直してください。');
    control.setValue(selected, true);
  }
  if (restored) {
    render();
    (async () => {
      try {
        const current = restored.current;
        const get = async url => { const r = await fetch(url); if (!r.ok) throw new Error('選択候補を取得できませんでした。'); return r.json(); };
        const members = await get(`/get_members?group=${cfg.group}`);
        await restoreSelect('member', members.members, current.member);
        if (current.member) {
          const costumes = await get(`/get_costumes?group=${cfg.group}&member=${encodeURIComponent(current.member)}`);
          await restoreSelect('costume', costumes.costumes, current.costume);
          if (current.costume) {
            const types = await get(`/get_types?group=${cfg.group}&member=${encodeURIComponent(current.member)}&costume=${encodeURIComponent(current.costume)}`);
            await restoreSelect('photo_type', types.types, current.photo_type);
          }
        }
        const mh = document.getElementById('member-hidden'), ch = document.getElementById('costume-hidden');
        if (mh) mh.value = current.member;
        if (ch) ch.value = current.costume;
        if (document.getElementById('quantity')) document.getElementById('quantity').value = current.quantity;
        if (cfg.feature === 'wishlist') await restoreSelect('infinite_member', members.members, restored.infinite || '');
        say('選択内容を復元しました。内容を確認してから保存してください。');
        if (cfg.authenticated && restored.user === null) {
          track('guest_resume'); persist(); // Bind to this account; no subsequent account inherits it.
        }
      } catch (error) { say(error.message); }
    })();
  }
});
