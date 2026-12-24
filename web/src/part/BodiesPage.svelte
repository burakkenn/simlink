<script lang="ts">
  /** The parts of an assembly with their materials, and how they are joined. */
  import { dec } from '../lib/format';
  import { rich, t } from '../lib/i18n.svelte';
  import { groupText } from './bodies';
  import { materialName } from './material';
  import { app } from '../lib/store.svelte';
  import { part } from './store.svelte';
</script>

<section class="screen" aria-label={t('Parçalar ve bağlantılar')}>
  <div class="nav"><button class="word" onclick={() => part.go('setup')}>‹ {t('Yüzeyler')}</button></div>
  <h2 tabindex="-1">{t('Parçalar')}</h2>
  <p class="small">{t('Parçaya dokun ya da listeden seç. Aynı parçalar tek satırda durur.')}</p>
  <ul>
    {#each part.groups as g, i (i)}
      {@const mat = part.materialOf(i)}
      <li class:sel={part.group === i}>
        <button class="who" aria-pressed={part.group === i} onclick={() => part.light(i)}><i style:background={g.tone}></i>
          <span><b>{groupText(g)}</b><small>{mat ? `${materialName(part.mats[i], app.material)} · ${mat.sy ? t('akma {v} MPa', { v: dec(mat.sy) }) : t('akma girilmedi')}` : t('Malzeme seçilmedi')}</small></span></button>
        <button class="word" aria-label={t('{ad} malzemesini seç', { ad: g.name })} onclick={() => part.editMaterial(i)}>{mat ? t('Değiştir') : t('Seç')} ›</button>
      </li>
    {/each}
  </ul>
  {#if part.view?.lapped}<p class="small">{t('Bazı parçalar iç içe geçiyor. Ortak yer küçük olan parçaya verildi.')}</p>{/if}
  <h3>{t('Bağlantılar')}</h3>
  {#if part.joints.length}
    <p class="small">{t('Birbirine değen parçaları SimLink kendisi buldu.')}</p>
    <ul>
      {#each part.joints as j, i (i)}
        <li class="joint"><b>{j.name}</b>
          <span class="two" role="group" aria-label={j.name}>
            <button class="word" class:on={!part.parts(i)} aria-pressed={!part.parts(i)} onclick={() => part.setJoint(i, false)}>{t('Yapışık')}</button>
            <button class="word" class:on={part.parts(i)} aria-pressed={part.parts(i)} onclick={() => part.setJoint(i, true)}>{t('Ayrılabilir')}</button>
          </span></li>
      {/each}
    </ul>
    <p class="small">{@html rich(t('**Yapışık:** kaynak ve yapıştırma için. **Ayrılabilir:** cıvatayla tutulan, birbirine yalnız yaslanan yüzeyler için; hesabı daha uzun sürer.'))}</p>
  {:else}<p class="err">{t('Birbirine değen parça bulunamadı. Aralarında boşluk varsa CAD programında kapatıp yeniden kaydet.')}</p>{/if}
</section>

<style>
  h3 { margin: 10px 0 -6px; font-size: 20px; font-weight: 800; letter-spacing: -0.02em; }
  ul { margin: 0; padding: 0; list-style: none; }
  li { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 52px; padding: 2px 8px; border-bottom: 1px solid color-mix(in srgb, var(--ink) 24%, transparent); }
  .joint { flex-wrap: wrap; gap: 0 12px; }
  li b { font-size: 16px; font-weight: 700; overflow-wrap: anywhere; }
  .sel { background: color-mix(in srgb, var(--ink) 12%, transparent); }
  .who { display: flex; flex: 1; align-items: center; gap: 12px; min-width: 0; min-height: 44px; padding: 4px 0; border-radius: 0; background: none; text-align: left; }
  .who:hover:not(:disabled) { background: none; }
  .who span { display: grid; min-width: 0; }
  small { font-size: 13px; color: var(--muted); }
  i { flex: none; width: 14px; height: 14px; border-radius: 4px; }
  .two { display: flex; gap: 16px; margin-left: auto; }
  .word { flex: none; font-size: 15px; white-space: nowrap; }
  .small :global(b) { color: var(--ink); font-size: inherit; }
</style>
