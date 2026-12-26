<script lang="ts">
  /** Yardımcı: the window under the menu on the right, and the button in the corner that opens and closes it. */
  import { tick } from 'svelte';
  import { short } from '../lib/format';
  import { t } from '../lib/i18n.svelte';
  import { app } from '../lib/store.svelte';
  import { material as mat } from '../material/lib/store.svelte';
  import { READY } from '../part/material';
  import { doctor, type Row } from '../part/doctor.svelte';
  import { changeText, placeOf } from '../part/doctorWords';
  import { part } from '../part/store.svelte';
  import { faceName, massText, partFailed } from '../part/words';
  import { again, found, KEEPS, LEAST, putLoad, putMaterial, showChange, wayText, type Card } from './cards';
  import { cut, onPick, place, PLACES } from './facts';
  import { helper as h } from './helper.svelte';

  type Of<K extends Card['kind']> = Extract<Card, { kind: K }>;
  let text = $state(''), log = $state<HTMLElement>(), heading = $state<HTMLElement>(), box = $state<HTMLElement>(), corner = $state<HTMLElement>();
  void h.look();

  // ---- its place: the room under what the menu holds
  const BAR = 76, PHONE = 1000;
  let W = $state(innerWidth), H = $state(innerHeight), menu = $state(0);
  /** the strip of the button; in a low window the menu needs every line */
  const ROW = $derived(H < 800 ? 56 : 72);
  const free = $derived(onPick());
  /** Malzeme before a file: no menu either, and nothing at the bottom right */
  const bare = $derived(app.step === 'mat' && !mat.hasWork);
  const talking = $derived(h.turns.length > 0 || h.page === 'settings' || !h.able);
  const tall = $derived.by(() => {
    const left = H - BAR - ROW - 12, room = left - menu;
    if (free || bare) return Math.min(560, left - (free ? 76 : 0));
    return Math.round(talking ? Math.min(Math.max(room, 0.47 * H), 640) : Math.min(Math.max(room, 270), 420));
  });
  function measure() {
    const inner = [...document.querySelectorAll<HTMLElement>('[data-menu]')].find((e) => e.offsetWidth), page = inner?.firstElementChild;
    if (!inner || !page) { menu = 0; return; }
    const kids = [...page.children].filter((e): e is HTMLElement => e instanceof HTMLElement && e.offsetHeight > 0), gap = parseFloat(getComputedStyle(page).rowGap) || 0;
    menu = Math.round(kids.reduce((n, e) => n + e.offsetHeight, 0) + gap * Math.max(kids.length - 1, 0) + parseFloat(getComputedStyle(inner).paddingTop) + 16);
  }
  $effect(() => {
    void [app.step, app.view, app.page, part.bay, part.screen, h.open, W, H];
    let id = requestAnimationFrame(measure);
    const seen = new MutationObserver(() => { cancelAnimationFrame(id); id = requestAnimationFrame(measure); });
    for (const e of document.querySelectorAll('[data-menu]')) seen.observe(e, { childList: true, subtree: true });
    return () => { seen.disconnect(); cancelAnimationFrame(id); };
  });
  $effect(() => { document.documentElement.style.setProperty('--dock', `${h.open && W >= PHONE && !free && !bare ? tall + ROW + 12 : ROW - (H < 800 ? 2 : 4)}px`); });
  $effect(() => () => document.documentElement.style.removeProperty('--dock'));

  // ---- the talk
  let of = part.file?.id;
  $effect(() => { const now = part.file?.id; if (now !== of) { if (of) h.clear(); of = now; } }); // another part: its numbers have no place in the talk
  $effect(() => { if (h.open && part.doctorKey) void doctor.open(part.doctorKey); }); // it can speak of them, and a plan is read from them
  $effect(() => { // an answer is read from its beginning: the question goes to the top
    if (h.turns.length) void tick().then(() => { const q = [...log?.querySelectorAll<HTMLElement>('.me') ?? []].at(-1); if (q && log) log.scrollTo({ top: q.offsetTop - log.offsetTop - 14 }); });
  });
  function send(e: Event) { e.preventDefault(); if (h.busy) return; void h.ask(text); text = ''; }
  async function close() { h.open = false; await tick(); corner?.focus({ preventScroll: true }); }
  async function show() { h.open = true; if (!h.ai) void h.look(); await tick(); heading?.focus({ preventScroll: true }); }

  // ---- the plan
  const curing = $derived(part.busy && part.job?.mode === 'doctor');
  const steps = $derived((part.job?.stage ?? '').split(' ').map(Number));
  const rho = $derived(part.job?.part?.setup.material.rho ?? null);
  const mass = (v: number) => (rho ? massText((v / 1000) * rho) : `${short(v / 1000)} cm³`);
  const FAILED = { denied: 'Giriş tamamlanmadı. Yeniden dene.', plan: 'Giriş oldu ama ChatGPT planını kullanma izni verilmedi. Yeniden deneyip izni aç.', offline: 'İnternete ulaşılamadı. Girişi yeniden dene.', late: 'Giriş 10 dakikada tamamlanmadı. Yeniden dene.' };
  async function use(card: Of<'plan'>, q: Row) {
    if (part.busy) return;
    card.done = t('Parça bu ölçüye geçti; dosyan değişmedi. Ölçüler ekranından geri alabilirsin. Sonucu görmek için yeniden çöz.');
    await part.useSizes(q.sizes);
  }
</script>

<svelte:window bind:innerWidth={W} bind:innerHeight={H} onkeydowncapture={(e) => { if (e.key === 'Escape' && !e.isComposing && h.open && box?.contains(document.activeElement)) { e.stopPropagation(); void close(); } }} />

{#snippet plan(card: Of<'plan'>)}
  {@const list = curing ? null : found(card)}
  <div class="line"><span>{t('Hedef')}</span><b>{t(card.goal === 'light' ? 'Hafiflet' : 'Güçlendir')}</b></div>
  <div class="line"><span>{t('En düşük güvenlik')}</span>
    <span class="step"><button aria-label={t('Azalt')} disabled={card.least <= LEAST.min || curing} onclick={() => (card.least = Math.max(LEAST.min, card.least - LEAST.step))}>−</button><b aria-live="polite">{short(card.least)}</b><button aria-label={t('Artır')} disabled={card.least >= LEAST.max || curing} onclick={() => (card.least = Math.min(LEAST.max, card.least + LEAST.step))}>+</button></span></div>
  {#each card.offered as k (k)}
    <label class="line"><span>{t(KEEPS[k])}</span><input type="checkbox" class="tick" checked={card.keep.includes(k)} disabled={curing} onchange={(e) => (card.keep = e.currentTarget.checked ? [...card.keep, k] : card.keep.filter((q) => q !== k))} /></label>
  {/each}
  {#if curing}
    <p class="found" role="status">{steps[1] ? t('ANSYS çözüyor: {i} / {n}', { i: steps[1], n: steps[2] }) : t('Denenecek değişiklikler aranıyor…')}</p>
    <div class="run"><i style:transform={`scaleX(${steps[1] ? (steps[1] - 1) / steps[2] : 0})`}></i></div>
    <button class="word" disabled={part.job?.stopping} onclick={() => part.stop()}>{t('Durdur')}</button>
  {:else if list}
    {#if list.length}
      <p class="found">{list.length === 1 ? t('Bir yol var:') : t(card.goal === 'light' ? '{n} yol var, en hafifi üstte:' : '{n} yol var, en sağlamı üstte:', { n: list.length })}</p>
      {#each list as q (q.i)}
        <button class="way" class:on={part.screen === 'doctor' && doctor.id === q.i} aria-pressed={part.screen === 'doctor' && doctor.id === q.i} onclick={() => showChange(q.i, card)}>
          {#each q.changes as c, k (k)}<span class="chg"><b>{placeOf(c, part.view!, doctor.all)}</b> {changeText(c)}</span>{/each}
          <span class="n"><b>{mass(q.volume)}</b><mark>{q.settled ? '' : '≈ '}{t('güvenlik {n}', { n: short(doctor.factor(q)) })}</mark></span>
        </button>
      {/each}
      <p class="small">{t('Şimdiki parça: {m}, güvenlik {n}. Birine bas, parçanın üstünde gör.', { m: mass(doctor.now!.volume), n: short(doctor.factor(doctor.now!)) })}</p>
      {@const picked = part.screen === 'doctor' ? list.find((q) => q.i === doctor.id) : undefined}
      <button class="primary wide" disabled={!picked || part.busy} onclick={() => use(card, picked!)}>{t('Seçili değişikliği uygula')}</button>
    {:else}
      <p class="found">{t('Denenen değişiklikler içinde bu şarta uyan yok. Güvenlik sınırını düşürüp yeniden bakabilirsin.')}</p>
    {/if}
    {#if again(card)}<button class="word" disabled={part.busy || app.busy} onclick={() => part.askDoctor(true, card.keep)}>{t('Bu şartla yeniden dene')}</button><p class="small">{t('Değişmeyecek ölçüler hiç denenmez, başka birleşimler çıkabilir. Yaklaşık 10 dakika.')}</p>{/if}
  {:else if !part.doctorFits}<p class="found">{t('Önce parçayı çöz, sonra hangi değişikliğin işe yaradığına bakarım.')}</p>
  {:else}
    <button class="primary wide" disabled={part.busy || app.busy} onclick={() => part.askDoctor(true, card.keep)}>{t('ANSYS’te dene')}</button>
    <p class="small">{t('Küçük değişiklikler tek tek çözülür, yaklaşık 10 dakika sürer. İTÜ VPN açık olmalı.')}</p>
    {#if part.job?.mode === 'doctor' && partFailed(part.job)}<p class="err" role="alert">{partFailed(part.job)}</p>{/if}
  {/if}
  {#if part.error && !curing}<p class="err" role="alert">{part.error}</p>{/if}
{/snippet}

{#snippet proposal(card: Card)}
  {#if card.done}<p class="small ok" role="status">{card.done}</p>
  {:else if card.kind === 'plan'}<div class="card">{@render plan(card)}</div>
  {:else if card.kind === 'load'}
    {@const face = part.face(card.face)}
    <div class="card">
      <div class="line"><span>{t('Yüzey')}</span><b>{face ? faceName(face) : '–'}</b></div>
      <div class="line"><span>{t(card.load.unit === 'MPa' ? 'Basınç' : 'Kuvvet')}</span><b>{card.load.text} {card.load.unit}{card.kg ? ` (${short(card.kg)} kg)` : ''}</b></div>
      <div class="line"><span>{t('Yön')}</span><b>{wayText(card.load)}</b></div>
      <button class="primary wide" disabled={part.busy} onclick={() => putLoad(card)}>{t('Yükü böyle gir')}</button>
      {#if card.others}<p class="small">{t('Öbür yüzeylerdeki yükler olduğu gibi kalır.')}</p>{/if}
    </div>
  {:else if card.kind === 'material'}
    {@const [, E, , sy, den] = READY.find(([n]) => n === card.name)!}
    <div class="card">
      <div class="line"><span>{t('Malzeme')}</span><b>{t(card.name)}</b></div>
      <p class="small">{t('Hazır değerler: E {e} GPa, akma {s} MPa, yoğunluk {d} g/cm³.', { e: short(E), s: short(sy), d: short(den) })}</p>
      <button class="primary wide" disabled={part.busy} onclick={() => putMaterial(card)}>{t('Bu malzemeyi seç')}</button>
    </div>
  {:else if card.kind === 'show'}<button class="primary wide" disabled={part.doctorKey !== card.key} onclick={() => showChange(card.change)}>{t('Parçanın üstünde göster')}</button>
  {:else}<button class="primary wide" onclick={() => part.go(card.screen)}>{t('{yer} ekranını aç', { yer: t(PLACES[card.screen]) })}</button>{/if}
{/snippet}

{#snippet asks(list: string[])}
  <div class="asks">{#each list as q (q)}<button onclick={() => h.ask(q)}>{q}</button>{/each}</div>
{/snippet}

{#snippet account()}
  {@const c = h.ai!.chatgpt}
  {#if c.waiting}
    <p role="status">{t('Tarayıcında ChatGPT sayfası açıldı. Orada giriş yapıp izin ver, sonra buraya dön.')}</p>
    <p class="acts">{#if c.link}<a href={c.link} target="_blank" rel="noreferrer">{t('Sayfa açılmadı mı? Buradan aç')}</a>{/if}<button class="word" onclick={h.giveUp}>{t('Vazgeç')}</button></p>
  {:else if c.signed}
    <p class="acts"><span>{c.email ? t('Giriş yapıldı: {e}', { e: c.email }) : t('Giriş yapıldı')}</span><button class="word" onclick={h.signOut}>{t('Çıkış yap')}</button></p>
  {:else}
    <button class="primary wide" onclick={h.signIn}>{t('ChatGPT ile giriş yap')}</button>
    {#if c.failed}<p class="err" role="alert">{t(FAILED[c.failed])}</p>{/if}
  {/if}
{/snippet}
{#snippet claude()}
  {#if !h.claude}<p class="small" role="status">{t('Claude Code aranıyor…')}</p>
  {:else if h.claude.signed}<p class="small ok">{t('Claude Code hazır.')}</p>
  {:else}
    <p>{h.claude.found ? t('Claude Code kurulu ama girişi yok ya da süresi bitmiş. Bir terminalde şunu çalıştırıp giriş yap:') : t('Bu bilgisayarda Claude Code bulunamadı. Kurup giriş yaptıktan sonra yeniden bak.')}</p>
    {#if h.claude.found}<code>claude auth login</code>{/if}
    <button class="word" onclick={() => { h.claude = null; void h.look(); }}>{t('Yeniden bak')}</button>
  {/if}
{/snippet}

<button class="toggle" class:open={h.open} bind:this={corner} aria-expanded={h.open} onclick={() => (h.open ? close() : show())}>
  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{#if h.open}<path d="m6 9 6 6 6-6" />{:else}<path d="M5 5h14a1.5 1.5 0 0 1 1.5 1.5v9A1.5 1.5 0 0 1 19 17h-7l-4.5 3.5V17H5a1.5 1.5 0 0 1-1.5-1.5v-9A1.5 1.5 0 0 1 5 5z" />{/if}</svg>{h.open ? t('Yardımcıyı kapat') : t('Yardımcı')}</button>
{#if h.open}
<aside class="help" class:free style:--tall={`${tall}px`} bind:this={box} aria-label={t('Yardımcı')}>
  <div class="head">
    <h2 tabindex="-1" bind:this={heading}>{h.page === 'settings' ? t('Ayarlar') : t('Yardımcı')}</h2>
    <span class="tools">
      {#if h.page === 'settings'}<button class="word" onclick={() => (h.page = 'talk')}>‹ {t('Sohbet')}</button>
      {:else}{#if h.turns.length}<button class="word" onclick={() => h.clear()}>{t('Temizle')}</button>{/if}<button class="word" onclick={() => (h.page = 'settings')}>{t('Ayarlar')}</button>{/if}
    </span>
  </div>

  {#if !h.ai}
    <div class="log set">{#if h.error}<p class="err" role="alert">{h.error}</p>{:else}<p class="small" role="status">{t('Hazırlanıyor…')}</p>{/if}</div>
  {:else if h.page === 'settings'}
    <div class="log set">
      <label class="line"><span><b>{t('Yardımcı açık')}</b><small>{t('Kapalıyken hiçbir yere bir şey gönderilmez.')}</small></span><input type="checkbox" class="tick" checked={h.ai.on} onchange={(e) => h.turn(e.currentTarget.checked)} /></label>
      {#if h.ai.on}
        <h3>{t('Hangi hesapla cevap versin?')}</h3>
        <div role="radiogroup" aria-label={t('Hesap')}>
          <label class="line"><span><b>ChatGPT</b><small>{t('ChatGPT aboneliğinle giriş yaparsın, ayrıca ücret ödemezsin.')}</small></span><input type="radio" name="who" checked={h.ai.who === 'chatgpt'} onchange={() => h.choose('chatgpt')} /></label>
          <label class="line"><span><b>Claude</b><small>{t('Bilgisayarındaki Claude Code üzerinden çalışır, onun hesabını kullanır.')}</small></span><input type="radio" name="who" checked={h.ai.who === 'claude'} onchange={() => h.choose('claude')} /></label>
        </div>
        {#if h.ai.who === 'chatgpt'}{@render account()}{:else}{@render claude()}{/if}
      {/if}
      {#if h.error}<p class="err" role="alert">{h.error}</p>{/if}
      <h3>{t('Ona ne gider?')}</h3>
      <p>{t('Sorun, bu sohbet, açık ekrandaki ölçüler ve yüzeyler, malzeme, yük ve ANSYS sonuç sayıları.')}</p>
      <h3>{t('Ne gitmez?')}</h3>
      <p>{t('STEP dosyan, test dosyaların, dosya adları ve bilgisayarındaki klasörler.')}</p>
    </div>
  {:else if !h.ai.on}
    <div class="log set"><p>{t('Yardımcı kapalı. SimLink’in geri kalanı aynen çalışır.')}</p><button class="primary wide" onclick={() => h.turn(true)}>{t('Yardımcıyı aç')}</button></div>
  {:else if !h.able && !h.turns.length}
    <div class="log set">
      <p>{t('Ekranda gördüğünü sorabilir, parçadan ne istediğini yazabilirsin. Cevabı yapay zekâ verir, sonuç sayıları hep ANSYS’ten gelir.')}</p>
      {#if h.ai.who === 'chatgpt'}{@render account()}{:else}{@render claude()}{/if}
      {#if h.error}<p class="err" role="alert">{h.error}</p>{/if}
      <p class="small">{t('Sorun ve ekrandaki sayılar bu hesaba gider, dosyaların gitmez. Başka bir hesap ya da kapatmak için Ayarlar’a bak.')}</p>
    </div>
  {:else}
    <div class="log" bind:this={log}>
      {#if !h.turns.length}
        <p class="lead">{t('Açık ekranı görüyorum:')} <b>{place()}</b>. {t('Merak ettiğini sor ya da parçadan ne istediğini yaz.')}</p>
        {@render asks(h.starts)}
      {/if}
      {#each h.turns as q, i (i)}
        {#if q.who === 'me'}<p class="me">{q.text}</p>
        {:else}
          <div class="ai" aria-live="polite" aria-busy={!q.ready}>
            {#if !q.ready && !q.shown}<p class="small think">{t('Bakıyor…')}</p>{/if}
            {#each cut(q.said, q.shown) as p, k (k)}<p>{#each p as w, j (j)}{#if 'text' in w}{w.text}{:else if w.ansys}<mark>{w.value}</mark>{:else}{w.value}{/if}{/each}</p>{/each}
            {#if q.error}<p class="err" role="alert">{q.error}</p>{#if i === h.turns.length - 1}<button class="word" onclick={() => h.retry()}>{t('Yeniden dene')}</button>{/if}{/if}
            {#if q.card}{@render proposal(q.card)}{/if}
            {#if q.ready && q.asks.length && i === h.turns.length - 1}{@render asks(q.asks)}{/if}
          </div>
        {/if}
      {/each}
      {#if !h.able && !h.busy}{#if h.ai.who === 'chatgpt'}{@render account()}{:else}{@render claude()}{/if}{/if}
    </div>
    <form onsubmit={send}>
      <label class="hidden" for="ask">{t('Sorun')}</label>
      <input id="ask" bind:value={text} placeholder={t('Sor ya da iste')} maxlength="2000" autocomplete="off" enterkeyhint="send" />
      <button class="primary" disabled={!text.trim() || h.busy}>{t('Sor')}</button>
      <p class="small">{t('Yapay zekâ yanılabilir.')} <mark>{t('Yeşil sayılar')}</mark> {t('ANSYS’ten gelir.')}</p>
    </form>
  {/if}
</aside>
{/if}

<style>
  .toggle { position: fixed; z-index: 6; right: var(--edge); bottom: 14px; display: inline-flex; align-items: center; gap: 8px; min-height: 46px; padding: 0 18px 0 14px; border-radius: 23px;
    background: var(--ink); color: var(--bg); font-size: 16px; font-weight: 800; }
  .toggle.open { background: var(--field); color: var(--ink); }
  .toggle:hover:not(:disabled) { background: color-mix(in srgb, var(--ink) 88%, var(--bg)); }
  .toggle.open:hover:not(:disabled) { background: color-mix(in srgb, var(--field) 85%, var(--ink)); }
  .toggle:focus-visible { outline: 3px solid var(--ink); }
  .help { position: fixed; z-index: 6; right: var(--edge); bottom: 72px; width: calc(var(--panel) - var(--edge) - 24px); height: var(--tall); display: flex; flex-direction: column; padding: 4px 16px 0;
    border: 1px solid var(--line); border-radius: 16px; background: var(--bg); transform-origin: 100% 100%; animation: come 200ms var(--ease-out); }
  @media (max-height: 799px) { .toggle { bottom: 5px; min-height: 44px; } .help { bottom: 56px; } }
  .free.help { bottom: 148px; box-shadow: 0 14px 44px rgba(0, 0, 0, 0.42); }
  @keyframes come { from { transform: scale(0.95); opacity: 0; } }
  .head, form { flex: none; }
  .head { display: flex; flex-wrap: wrap; align-items: center; gap: 0 10px; }
  h2 { margin: 0; font-size: 22px; font-weight: 800; letter-spacing: -0.035em; line-height: 1.1; outline: none; white-space: nowrap; }
  .tools { display: flex; gap: 18px; margin-left: auto; }
  .tools .word { font-size: 15px; min-height: 44px; }
  .log { flex: 1; min-height: 0; overflow-y: auto; overscroll-behavior: contain; margin: 0 -8px; padding: 10px 8px 16px; display: flex; flex-direction: column; gap: 14px; font-size: 16px; line-height: 1.5; }
  .log { mask-image: linear-gradient(transparent, #000 14px); }
  .log p { margin: 0; }
  form input::placeholder { color: var(--muted); opacity: 1; }
  .lead { color: var(--muted); }
  .lead b { color: var(--ink); }
  .me { align-self: flex-end; max-width: 88%; padding: 9px 14px; border-radius: 14px; background: var(--tint); font-weight: 600; }
  .ai { display: flex; flex-direction: column; gap: 10px; }
  .think { animation: pulse 1s ease-in-out infinite; }
  @keyframes pulse { 50% { opacity: 0.4; } }
  mark { background: none; color: var(--accent-ink); font-weight: 800; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .small { font-size: 13px; line-height: 1.45; color: var(--muted); }
  .small.ok { color: var(--ok); font-weight: 600; }
  .asks { display: flex; flex-wrap: wrap; gap: 8px; }
  .asks button { min-height: 44px; padding: 8px 12px; border: 1.5px solid var(--muted); border-radius: 12px; background: none; font-size: 14px; font-weight: 600; line-height: 1.35; text-align: left; }
  .card { display: flex; flex-direction: column; gap: 10px; padding: 6px 16px 16px; border-radius: 14px; background: var(--card); }
  .line { display: flex; align-items: center; justify-content: space-between; gap: 14px; min-height: 48px; border-bottom: 1px solid var(--line); }
  .card .line { margin-bottom: -10px; }
  .card .line + :not(.line) { margin-top: 12px; }
  .line b { font-weight: 700; }
  .line small { display: block; font-size: 13px; line-height: 1.4; color: var(--muted); }
  .step { display: flex; align-items: center; gap: 4px; }
  .step b { min-width: 2.2em; text-align: center; font-variant-numeric: tabular-nums; }
  .step button { width: 44px; height: 44px; padding: 0; border-radius: 10px; background: var(--field); font-size: 20px; font-weight: 700; }
  .tick, input[type='radio'] { flex: none; width: 24px; height: 24px; min-height: 0; margin: 10px; accent-color: var(--accent-fill); }
  .found { font-weight: 700; line-height: 1.4; }
  .way { display: grid; gap: 2px; padding: 10px 12px; border: 1.5px solid var(--line); border-radius: 11px; background: none; text-align: left; font-size: 15px; line-height: 1.35; }
  .way.on, .way.on:hover { border-color: var(--accent-ink); background: var(--tint); }
  .chg { color: var(--muted); }
  .chg b { color: var(--ink); }
  .log::after { content: ''; flex: none; height: 0; }
  .log:has(.ai)::after { height: 45%; }
  .n { display: flex; gap: 16px; }
  .run { height: 6px; border-radius: 3px; background: var(--field); overflow: hidden; }
  .run i { display: block; height: 100%; background: var(--accent); transform-origin: left; transition: transform 240ms linear; }
  .wide { width: 100%; min-height: 48px; font-size: 16px; font-weight: 800; }
  form { display: grid; grid-template-columns: 1fr auto; gap: 6px 8px; padding: 8px 0 8px; border-top: 1px solid var(--line); }
  form input { min-width: 0; min-height: 44px; background: var(--card); border-color: var(--muted); font-size: 16px; }
  form button { min-height: 44px; padding: 0 20px; font-size: 16px; font-weight: 800; }
  form p { grid-column: 1 / -1; margin: 0; }
  .acts { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 18px; overflow-wrap: anywhere; }
  .acts .word, .card .word, .ai > .word { font-size: 15px; }
  .card .word, .ai > .word { align-self: flex-start; }
  code { padding: 10px 12px; border-radius: 10px; background: var(--card); font-size: 15px; user-select: all; }
  .set h3 { margin: 10px 0 -6px; font-size: 16px; font-weight: 800; }
  .hidden { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  @media (max-width: 999px) {
    .help, .free.help { inset: 50% 0 68px; width: auto; height: auto; padding: 0 var(--edge); border-width: 1px 0; border-radius: 18px 18px 0 0; }
    .help > * { width: 100%; max-width: 620px; margin-inline: auto; }
    @keyframes come { from { transform: translateY(28px); opacity: 0; } }
  }
</style>
