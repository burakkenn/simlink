<script lang="ts">
  /** The material of the part: a short list, the tested one, or typed by hand. */
  import { t } from '../lib/i18n.svelte';
  import { app } from '../lib/store.svelte';
  import { BOXES, GROUPS, noteOf, otherTest, TEST, wrong, type Box } from './material';
  import { groupText } from './bodies';
  import { part } from './store.svelte';

  const TEXT: Record<Box, [name: string, unit: string, note: string, range: string]> = {
    E: ['Elastisite modülü, E', 'GPa', 'Şart', '1 ile 1000 GPa arasında olmalı'],
    nu: ['Poisson oranı, ν', '', 'Şart', '0 ile 0,5 arasında olmalı'],
    sy: ['Akma gerilmesi', 'MPa', 'Boşsa “Dayanıyor” demez', 'Sıfırdan büyük olmalı'],
    rho: ['Yoğunluk', 'g/cm³', 'Boşsa kütle yazmaz', 'Sıfırdan büyük olmalı'],
  };
  const back = $derived(part.many ? 'bodies' as const : 'setup' as const);
  const on = (name: string) => part.mat.from === name && !part.mat.own && !otherTest(part.mat, app.material);
  const source = $derived(!part.mat.from ? t('Listeden seç ya da değerleri elle yaz.') : part.mat.own ? t('Değerleri elle değiştirdin.')
    : otherTest(part.mat, app.material) ? t('Bu değerler önceki bir çekme testinden.')
    : part.mat.from === TEST ? t('E ve akma çekme testinden, ν Malzeme adımındaki kutudan geldi. Yoğunluğu istersen elle yaz.')
    : `${t(noteOf(part.mat.from))} ${t('Malzemenin belgesi varsa oradaki sayıları yaz.')}`);
</script>

<section class="screen" aria-label={t('Malzeme')}>
  <div class="nav"><button class="word" onclick={() => part.go(back)}>‹ {part.many ? t('Parçalar') : t('Kendi parçan')}</button></div>
  <h2 tabindex="-1">{t('Malzeme')}</h2>
  {#if part.many}<p class="small">{groupText(part.groups[part.at])}</p>{/if}
  <div role="group" aria-label={t('Kendi testin')}>
    <p class="title">{t('Kendi testin')}</p>
    <div class="list"><button class="word" class:on={on(TEST)} aria-pressed={on(TEST)} disabled={!app.material} aria-describedby={app.material ? undefined : 'no-test'} onclick={() => part.choose(TEST, app.material)}>{t(TEST)}</button>
      {#if !app.material}<small id="no-test">{t('Önce Malzeme adımında test dosyanı yükle.')}</small>{/if}</div>
  </div>
  <div role="group" aria-label={t('Hazır malzemeler')}>
    <p class="title">{t('Hazır malzemeler')}</p>
    {#each GROUPS as [group, list] (group)}
      <div class="kind" role="group" aria-label={t(group)}><span aria-hidden="true">{t(group)}</span>
        <div class="list">{#each list as m (m.name)}<button class="word" class:on={on(m.name)} aria-pressed={on(m.name)} aria-label={t(m.name)} onclick={() => part.choose(m.name, null)}>{t(m.short ?? m.name)}</button>{/each}</div></div>
    {/each}
  </div>
  <div class="boxes">
    {#each BOXES as b (b)}
      {@const [name, unit, note, range] = TEXT[b]}
      {@const bad = wrong(b, part.mat.text[b])}
      {@const red = bad === 'number' || bad === 'range'}
      <label class="box">
        <span><b>{t(name)}</b><small class:red>{red ? (bad === 'number' ? t('Sayı değil') : t(range)) : part.mat.text[b].trim() ? '' : t(note)}</small></span>
        <input inputmode="decimal" autocomplete="off" aria-label={unit ? `${t(name)} (${unit})` : t(name)} aria-invalid={red} value={part.mat.text[b]} oninput={(e) => part.type(b, e.currentTarget.value)} />
        <i>{unit}</i>
      </label>
    {/each}
  </div>
  <p class="small">{source}</p>
  <div class="solve-foot"><button class="primary wide" disabled={!part.material} onclick={() => part.go(back)}>{t('Bunu kullan')}</button></div>
</section>

<style>
  .title { font-size: 16px; font-weight: 700; }
  .list { display: flex; flex-wrap: wrap; align-items: center; gap: 0 20px; }
  .list .word { font-size: 16px; }
  .kind { display: grid; grid-template-columns: 92px 1fr; align-items: baseline; }
  .kind + .kind { border-top: 1px solid color-mix(in srgb, var(--ink) 14%, transparent); }
  .kind > span { font-size: 14px; color: var(--muted); }
  .boxes { border-top: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); }
  .box { display: grid; grid-template-columns: 1fr 104px 46px; align-items: center; gap: 10px; min-height: 56px; padding: 5px 0;
    border-bottom: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); }
  .box > span { display: grid; }
  b { font-size: 15px; font-weight: 700; }
  small { font-size: 13px; color: var(--muted); }
  small.red { color: var(--bad); font-weight: 700; }
  i { font-style: normal; font-size: 14px; color: var(--muted); }
  input { width: 100%; text-align: right; }
</style>
