<script lang="ts">
  /** Where the part is held, where it is loaded, of what it is made; then Çöz. */
  import Icon from '../components/Icon.svelte';
  import { dec, short } from '../lib/format';
  import { parseNum } from '../lib/parse';
  import { rich, t, tr } from '../lib/i18n.svelte';
  import { app } from '../lib/store.svelte';
  import type { Dir, Face, Unit } from './api';
  import { bodyName } from './bodies';
  import { materialName } from './material';
  import { part } from './store.svelte';
  import { faceName, massText, partFailed, partJobText, sizeText, totalText, weightText } from './words';

  /** the list scrolls by itself: heading, buttons and Çöz stand still; what was just chosen comes into sight */
  let list = $state<HTMLElement>();
  let more = $state(false);
  let had = 0;
  const measure = () => { more = !!list && list.scrollHeight - list.scrollTop - list.clientHeight > 6; };
  $effect(() => {
    const n = part.fixed.length + part.loads.length, grew = n > had;
    had = n;
    if (!list) return;
    if (grew) (part.tool === 'fix' ? list.children[part.fixed.length - 1] : list.children[n - 1])?.scrollIntoView({ block: 'nearest' });
    measure();
    const seen = new ResizeObserver(measure);
    seen.observe(list);
    return () => seen.disconnect();
  });
  const mat = $derived(part.material);
  const matName = $derived(materialName(part.mat, app.material));
  const joints = $derived(part.joints.map((_, i) => part.parts(i)));
  const named = (face: Face) => [part.bodyOf(face) && bodyName(part.bodyOf(face)!), faceName(face)].filter(Boolean).join(', ');
  const WHY = { material: 'Önce malzemeyi gir.', fix: 'Önce en az bir yüzeyi sabitle.', load: 'Şimdi bir yüzeye yük uygula.', value: 'Yük için sıfırdan büyük bir sayı yaz.', density: 'Kendi ağırlığı için malzemenin yoğunluğunu gir.', range: 'Ölçüler ekranında yazdığın aralığı düzelt.', play: 'Pim boşluğu 0 ile delik çapının %15\'i arasında olmalı.' };
  const range = part.range;
  const failed = $derived(partFailed(part.about));
  const otherBusy = $derived(app.busy || app.calibBusy);
  const dirs = (id: number, unit: Unit, now: Dir): [Dir, string][] => // the free one comes from Canlı dene
    [...(now === 'v' ? [['v', t('Serbest')] as [Dir, string]] : []), ...(part.face(id)?.normal || unit === 'MPa' ? [['n', t('Dik')] as [Dir, string]] : []), ...(unit === 'N' ? (['X', 'Y', 'Z'] as const).map((d): [Dir, string] => [d, d]) : [])];
</script>

<section class="screen setup" aria-label={t('Kendi parçan')}>
  <div class="nav">
    <button class="word" onclick={() => part.go('pick')}>‹ {t('Dosya seç')}</button>
    {#if part.resultScreen && !part.busy}<button class="word" onclick={() => part.go(part.resultScreen!)}>{t('Sonuç')} ›</button>{/if}
  </div>
  <h2 tabindex="-1">{t('Kendi parçan')}</h2>
  {#if part.view}<p class="about">{part.view.name} · {sizeText(part.view.size)}{part.mass ? ` · ${massText(part.mass)}` : ''}</p>{/if}

  <div class="choices" inert={part.busy} class:dim={part.busy}>
    {#if part.many}
    <button class="material" onclick={() => part.go('bodies')}>
      <span><small>{t('Parçalar ve bağlantılar')}</small><b>{t('{n} parça, {m} bağlantı', { n: part.view!.bodies!.length, m: part.view!.pairs!.length })}</b>
        <small>{part.missing === 'material' ? t('Malzemesi seçilmemiş parça var') : joints.every((x) => !x) ? t('Bütün bağlantılar yapışık') : joints.every((x) => x) ? t('Bütün bağlantılar ayrılabilir') : t('Bazı bağlantılar ayrılabilir')}</small></span>
      <span class="go">{part.missing === 'material' ? t('Seç') : t('Değiştir')} ›</span>
    </button>
    {:else}
    <button class="material" onclick={() => part.go('material')}>
      <span><small>{t('Malzeme')}</small><b>{mat ? matName : t('Seçilmedi')}</b>
        {#if mat}<small>E {short(mat.E / 1000)} GPa · {mat.sy ? t('akma {v} MPa', { v: dec(mat.sy) }) : t('akma girilmedi')}</small>{/if}</span>
      <span class="go">{mat ? t('Değiştir') : t('Seç')} ›</span>
    </button>
    <button class="material" onclick={() => part.go('sizes')}>
      <span><small>{t('Ölçüler')}</small><b>{range.steps.length ? t('{n} ölçü çözülecek', { n: range.steps.length }) : part.sizing.changes.length ? t('{n} değişiklik', { n: part.sizing.changes.length }) : t('Dosyadaki gibi')}</b>
        <small>{range.steps.length ? [`${range.name}: ${range.span}`, ...part.sizing.changes.map((c) => `${c.name}: ${c.text}`)].join(', ') : part.sizing.changes.length ? part.sizing.changes.map((c) => `${c.name}: ${c.text}`).join(', ') : t('Delik, yuvarlatma, yüzey')}</small></span>
      <span class="go">{t('Değiştir')} ›</span>
    </button>
    {/if}
    <div class="tools" role="group" aria-label={t('Ne seçiyorsun')}>
      <button class="word" class:on={part.tool === 'fix'} aria-pressed={part.tool === 'fix'} onclick={() => { part.tool = 'fix'; part.hint = null; }}>{t('Sabitle')}</button>
      <button class="word" class:on={part.tool === 'load'} aria-pressed={part.tool === 'load'} onclick={() => { part.tool = 'load'; part.hint = null; }}>{t('Yük uygula')}</button>
    </div>
    <p class="hint" role="status">{part.hint === 'fixed' ? t('Bu yüzey sabitlenmiş. Yük vermek için önce listeden kaldır.')
      : part.hint === 'loaded' ? t('Bu yüzeye yük verilmiş. Sabitlemek için önce listeden kaldır.')
      : part.tool === 'fix' ? t('Parçanın tutulduğu yüzeye dokun.') : t('Yükün bindiği yüzeye dokun.')}</p>
    {#if !part.fixed.length && !part.loads.length}<p class="empty">{t('Henüz yüzey seçmedin. Parçayı sürükleyerek çevirebilirsin.')}</p>{/if}
      <ul bind:this={list} class:more onscroll={measure}>
        {#each part.fixed as id (id)}
          {@const face = part.face(id)}
          {#if face}{@const name = `${t('Sabit')}: ${named(face)}`}
            <li><i class="fix"></i><b>{name}</b><button class="x" aria-label={t('{ne} seçimini kaldır', { ne: name })} onclick={() => part.remove(id)}>×</button></li>{/if}
        {/each}
        {#each part.loads as q (q.face)}
          {@const face = part.face(q.face)}
          {#if face}{@const name = `${t('Yük')}: ${named(face)}`}
            <li>
              <i class="load"></i><b>{name}</b><button class="x" aria-label={t('{ne} seçimini kaldır', { ne: name })} onclick={() => part.remove(q.face)}>×</button>
              <div class="edit">
                <span class="value">
                  <input inputmode="decimal" autocomplete="off" aria-label={`${name}, ${t('büyüklük')}`} aria-invalid={!((parseNum(q.text) ?? 0) > 0)} value={q.text} oninput={(e) => part.setLoad(q.face, { text: e.currentTarget.value })} />
                  <span class="units" role="group" aria-label={t('Birim')}>
                    {#each ['N', 'MPa'] as const as u (u)}<button class="word" class:on={q.unit === u} aria-pressed={q.unit === u} onclick={() => part.setLoad(q.face, { unit: u })}>{u}</button>{/each}
                  </span>
                </span>
                <span class="dirs" role="group" aria-label={t('Yön')}>
                  {#each dirs(q.face, q.unit, q.dir) as [d, text] (d)}<button class="word" class:on={q.dir === d} aria-pressed={q.dir === d} onclick={() => part.setLoad(q.face, { dir: d })}>{text}</button>{/each}
                  <button class="word" aria-pressed={q.sign !== (q.dir === 'Z' ? -1 : 1)} onclick={() => part.setLoad(q.face, { sign: -q.sign })}>{t('Ters çevir')}</button>
                </span>
                {#if q.unit === 'N' && face.kind === 'hole'}
                  <label class="play"><small>{t('Pim boşluğu')}</small>
                    <input inputmode="decimal" autocomplete="off" placeholder="0" aria-label={`${name}, ${t('Pim boşluğu')}, mm`} aria-invalid={part.playOf(q) === null} value={q.play ?? ''} oninput={(e) => part.setLoad(q.face, { play: e.currentTarget.value })} />
                    <small>mm</small></label>
                  <small class="total">{t('Delik çapı eksi pim çapı. Boşsa pim sıkı geçiyor sayılır; bol pimde gerilme daha yüksektir.')}</small>
                {/if}
                {#if q.unit === 'MPa' && (parseNum(q.text) ?? 0) > 0}<small class="total">{totalText(face, parseNum(q.text)!)}</small>{/if}
              </div>
            </li>{/if}
        {/each}
        <li class="weight">
          <i class="own-weight"></i><b>{t('Kendi ağırlığı')}{part.mass ? `: ${weightText(part.mass)}` : ''}</b>
          <div class="edit">
            <span class="units" role="group" aria-label={t('Kendi ağırlığı')}>
              <button class="word" class:on={!part.weight} aria-pressed={!part.weight} onclick={() => (part.weight = null)}>{t('Yok')}</button>
              <button class="word" class:on={!!part.weight} aria-pressed={!!part.weight} onclick={() => (part.weight ??= { dir: 'Z', sign: -1 })}>{t('Var')}</button>
            </span>
            {#if part.weight}{@const w = part.weight}
              <span class="dirs" role="group" aria-label={t('Aşağı yön')}>
                <small>{t('Aşağı yön')}</small>
                {#each ['X', 'Y', 'Z'] as const as d (d)}<button class="word" class:on={w.dir === d} aria-pressed={w.dir === d} onclick={() => (part.weight = { dir: d, sign: -1 })}>{d}</button>{/each}
                <button class="word" aria-pressed={w.sign === 1} onclick={() => (part.weight = { ...w, sign: -w.sign })}>{t('Ters çevir')}</button>
              </span>{/if}
          </div>
        </li>
      </ul>
  </div>

  <div class="solve-foot">
  {#if part.busy}
    <button class="stop" disabled={part.job?.stopping} onclick={() => part.stop()}><Icon name="stop" size={16} /> {t('Durdur')}</button>
    <div class="bar" role="progressbar" aria-label={t('Çözüm')}><span></span></div>
    <p class="small" role="status">{partJobText(part.job)}</p>
  {:else}
    <button class="primary wide" disabled={!!part.missing || otherBusy || part.sizing.busy || range.checking} onclick={() => part.run()}>{range.steps.length ? t('Çöz ({n} ölçü)', { n: range.steps.length }) : t('Çöz')}</button>
    <p class="small">{#if part.missing === 'floating'}{t('{ad} hiçbir sabit yüzeye bağlı değil. Ona değen bir parçayla bağlantısını yapışık yap ya da onu da sabitle.', { ad: bodyName(part.floating[0]) })}{:else if part.missing}{t(WHY[part.missing])}{:else if otherBusy}{t('Hazır numunelerde bir çözüm sürüyor; bitince çözebilirsin.')}{:else}{@html rich(t('ANSYS lisansı için **İTÜ VPN açık olmalı.**'))}{/if}</p>
  {/if}
  {#if part.error}<p class="err" role="alert">{tr(part.error)}</p>{:else if failed}<p class="err" role="alert">{failed}</p>{/if}
  {#if part.about?.state === 'durduruldu' && !part.busy && !part.resultScreen}<p class="small" role="status">{t('Çözüm durduruldu.')}</p>{/if}
  </div>
</section>

<style>
  @media (min-width: 1000px) {
    .setup { min-height: 0; }
    .setup .choices { flex: 1 1 0; min-height: 0; }
    .setup .choices > * { flex: none; }
    .setup .choices ul { flex: 0 1 auto; min-height: 0; overflow-y: auto; }
    .setup ul.more { mask-image: linear-gradient(to top, transparent, #000 40px); }
  }
  @media (min-width: 1000px) and (max-height: 820px) {
    .setup { gap: 8px; }
    .setup .choices { gap: 6px; }
    .setup h2 { font-size: 28px; }
    .setup .material { padding: 5px 0; min-height: 50px; }
    .setup .material + .material { margin-top: -7px; }
    .setup .solve-foot { padding: 6px 0 8px; gap: 5px; }
    .setup li { padding: 0; }
  }
  /* two rows one above the other: each on one line, so that the list keeps its place */
  @media (min-width: 1000px) and (max-height: 740px) {
    .setup .material:has(+ .material), .setup .material + .material { min-height: 38px; padding: 0; }
    .setup .material:has(+ .material) > span:first-child, .setup .material + .material > span:first-child { display: flex; align-items: baseline; gap: 10px; }
    .setup .material:has(+ .material) b ~ small, .setup .material + .material b ~ small { display: none; }
  }
  @media (min-width: 1000px) and (max-height: 640px) {
    .setup { gap: 4px; margin-top: -10px; }
    .setup .choices { gap: 4px; }
    .setup h2 { font-size: 24px; }
    .setup .about { margin: 0; }
    .setup .solve-foot { padding: 4px 0; gap: 2px; }
    .setup .solve-foot .wide { min-height: 44px; }
  }
  .material + .material { margin-top: -13px; }
  .about { font-size: 14px; color: var(--muted); overflow-wrap: anywhere; }
  .choices { display: flex; flex-direction: column; gap: 12px; transition: opacity 150ms; }
  .dim { opacity: 0.55; }
  .material { display: flex; align-items: center; justify-content: space-between; gap: 14px; width: 100%; min-height: 56px; padding: 12px 0; border-radius: 0;
    border-block: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); background: none; text-align: left; }
  .material:hover:not(:disabled) { background: none; }
  .material:hover .go { text-decoration: underline; text-underline-offset: 4px; }
  .material > span:first-child { display: grid; min-width: 0; }
  small { font-size: 13px; color: var(--muted); }
  b { font-size: 16px; font-weight: 700; }
  .go { flex: none; font-size: 16px; font-weight: 700; }
  .tools { display: flex; gap: 26px; border-bottom: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); }
  .hint { font-size: 16px; font-weight: 700; }
  .empty { padding: 6px 0; font-size: 14px; color: var(--muted); }
  ul { margin: 0; padding: 0; list-style: none; }
  li { display: grid; grid-template-columns: 14px 1fr 44px; align-items: center; gap: 0 10px; padding: 4px 0; border-bottom: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); }
  i { width: 14px; height: 14px; border-radius: 4px; }
  .fix { background: #3f54b8; }
  .load { background: #ff6b2c; }
  .own-weight { background: #8fb8a8; }
  .weight { margin-top: 14px; }
  .weight b { grid-column: 2 / -1; }
  .total { flex-basis: 100%; }
  .dirs small { align-self: center; }
  .x { min-height: 44px; padding: 0; background: none; font-size: 22px; color: var(--muted); }
  .edit { grid-column: 2 / -1; display: flex; flex-wrap: wrap; align-items: center; gap: 4px 18px; padding-bottom: 8px; }
  .edit input { width: 92px; }
  .play { display: flex; align-items: center; gap: 10px; }
  .edit .word { min-width: 26px; font-size: 16px; }
  .value, .units { display: flex; align-items: center; gap: 12px; }
  .dirs { display: flex; gap: 18px; }
  .stop { display: inline-flex; align-items: center; justify-content: center; gap: 6px; min-height: 50px; border-radius: 12px; font-size: 16px; font-weight: 700; }
  .bar { height: 6px; border-radius: 3px; background: color-mix(in srgb, var(--ink) 24%, transparent); overflow: hidden; }
  .bar span { display: block; width: 30%; height: 100%; border-radius: 3px; background: var(--ink); animation: along 1.6s ease-in-out infinite alternate; }
  @keyframes along { from { transform: translateX(-20%); } to { transform: translateX(255%); } }
  .small :global(b) { color: var(--ink); font-size: inherit; }
</style>
