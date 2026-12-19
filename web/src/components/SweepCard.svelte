<script lang="ts">
  import { symHtml, symInHtml } from '../lib/sym';
  import Field from './Field.svelte';
  import NumberBox from './NumberBox.svelte';
  import Icon from './Icon.svelte';
  import { app, MAX_SWEPT } from '../lib/store.svelte';
  import { sweepTime } from '../lib/view';
  import { rich, t, tr } from '../lib/i18n.svelte';

  const tpl = $derived(app.template);
  const picked = $derived(Object.keys(app.sweep));
  const valid = $derived(app.count ? app.count.n - app.count.n_invalid : 0);
  const err = $derived(app.error?.field === 'sweep' ? tr(app.error.message) : null);
</script>

{#if tpl}
  <section class="card pad">
    <h2>{t('Parametre taraması')}</h2>
    <p class="hint">{t('En fazla {n} parametre seç; boş bırakırsan tek çözüm yapılır.', { n: MAX_SWEPT })}</p>
    <div class="chips">
      {#each tpl.params as p (p.name)}
        <button class="pick" class:on={picked.includes(p.name)} aria-pressed={picked.includes(p.name)}
          disabled={!picked.includes(p.name) && picked.length >= MAX_SWEPT}
          onclick={() => app.toggleSweep(p.name)}>{@html symHtml(tr(p.label))}</button>
      {/each}
    </div>
    {#each picked as name (name)}
      {@const p = tpl.params.find((x) => x.name === name)}
      <div class="row">
        <span class="pname">{@html symHtml(tr(p?.label ?? ''))}</span>
        <Field label={t('Başlangıç')}><NumberBox value={app.sweep[name][0]} onchange={(v) => app.setSweep(name, 0, v)} /></Field>
        <Field label={t('Bitiş')}><NumberBox value={app.sweep[name][1]} onchange={(v) => app.setSweep(name, 1, v)} /></Field>
        <Field label={t('Değer sayısı')}><NumberBox value={app.sweep[name][2]} onchange={(v) => app.setSweep(name, 2, v)} /></Field>
      </div>
    {/each}
    {#if err}
      <p class="msg bad" role="alert">{err}</p>
    {:else if app.count}
      {#if app.templateKey === 'plate'}
        <p class="msg">{@html rich(t('Toplam **`{n}`** durum çözülecek (her biri ağ kontrolü için en az iki kez).', { n: valid }))}</p>
      {:else}
        <p class="msg">{@html rich(t('Toplam **`{n}`** durum çözülecek · **{süre}**', { n: valid, süre: sweepTime(app.templateKey, valid) || '—' }))}</p>
      {/if}
      {#if app.count.n_invalid > 0}
        <p class="msg warn"><Icon name="warn" size={16} />{t('{n} durum geçersiz, çözülmeyecek: {neden}', { n: app.count.n_invalid, neden: tr(app.count.first_reason ?? '') })}</p>
      {/if}
    {/if}
  </section>
{/if}

<style>
  .pad { padding: 16px 18px; display: flex; flex-direction: column; gap: 10px; }
  h2 { margin: 0; font-size: 15px; }
  .hint { margin: 0; font-size: 12px; color: var(--muted); }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; }
  .pick { padding: 5px 12px; font-size: 13px; }
  .pick.on { background: var(--tab-active); color: var(--tab-active-ink); }
  .pick.on::before { content: '✓' / ''; margin-right: 0.35em; }
  .row { display: flex; flex-wrap: wrap; align-items: flex-start; gap: 4px 12px; }
  .pname { width: 176px; padding-top: 24px; font-weight: 600; }
  .msg { margin: 0; display: flex; align-items: center; gap: 6px; font-size: 13px; color: var(--muted); }
  .msg b { color: var(--ink); }
  .msg.warn { color: var(--warn); }
  .msg.bad { color: var(--bad); }
</style>
