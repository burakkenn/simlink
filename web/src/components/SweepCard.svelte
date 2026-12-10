<script lang="ts">
  import Field from './Field.svelte';
  import NumberBox from './NumberBox.svelte';
  import Icon from './Icon.svelte';
  import { app, MAX_SWEPT } from '../lib/store.svelte';
  import { sweepTime } from '../lib/view';

  const t = $derived(app.template);
  const picked = $derived(Object.keys(app.sweep));
  const err = $derived(app.error?.field === 'sweep' ? app.error.message : null);
</script>

{#if t}
  <section class="card pad">
    <h2>Parametre taraması</h2>
    <p class="hint">En fazla {MAX_SWEPT} parametre seç; boş bırakırsan tek çözüm yapılır.</p>
    <div class="chips">
      {#each t.params as p (p.name)}
        <button class="pick" class:on={picked.includes(p.name)}
          disabled={!picked.includes(p.name) && picked.length >= MAX_SWEPT}
          onclick={() => app.toggleSweep(p.name)}>{p.label}</button>
      {/each}
    </div>
    {#each picked as name (name)}
      {@const p = t.params.find((x) => x.name === name)}
      <div class="row">
        <span class="pname">{p?.label}</span>
        <Field label="Başlangıç"><NumberBox value={app.sweep[name][0]} onchange={(v) => app.setSweep(name, 0, v)} /></Field>
        <Field label="Bitiş"><NumberBox value={app.sweep[name][1]} onchange={(v) => app.setSweep(name, 1, v)} /></Field>
        <Field label="Adım sayısı"><NumberBox value={app.sweep[name][2]} onchange={(v) => app.setSweep(name, 2, v)} /></Field>
      </div>
    {/each}
    {#if err}
      <p class="msg bad" role="alert">{err}</p>
    {:else if app.count}
      {#if app.templateKey === 'plate'}
        <p class="msg">Toplam <b class="mono">{app.count.n}</b> durum çözülecek (her biri ağ kontrolü için iki kez).</p>
      {:else}
        <p class="msg">Toplam <b class="mono">{app.count.n}</b> durum çözülecek · <b>{sweepTime(app.templateKey, app.count.n)}</b></p>
      {/if}
      {#if app.count.n_invalid > 0}
        <p class="msg warn"><Icon name="warn" size={16} />{app.count.n_invalid} durum geçersiz, çözülmeyecek: {app.count.first_reason}</p>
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
  .pick.on { background: var(--tint); color: var(--accent-ink); box-shadow: inset 0 0 0 1px var(--accent); }
  .row { display: flex; flex-wrap: wrap; align-items: flex-start; gap: 4px 12px; }
  .pname { width: 176px; padding-top: 24px; font-weight: 600; }
  .msg { margin: 0; display: flex; align-items: center; gap: 6px; font-size: 13px; color: var(--muted); }
  .msg b { color: var(--ink); }
  .msg.warn { color: var(--warn); }
  .msg.bad { color: var(--bad); }
</style>
