<script lang="ts">
  /** A tool that has not worked on this part yet: what it does, how long it takes, or why it cannot be used. */
  import Icon from '../components/Icon.svelte';
  import { rich, t, tr } from '../lib/i18n.svelte';
  import { app } from '../lib/store.svelte';
  import { part } from './store.svelte';
  import { TOOLS, WHY } from './tools';
  import { partFailed, partJobText } from './words';

  const q = $derived(TOOLS.find((l) => l.id === part.extra)!);
  const why = $derived(part.whyNot(q.id)), no = $derived(why && WHY[why]);
  const doctor = $derived(q.id === 'doctor');
  const otherBusy = $derived(app.busy || app.calibBusy);
  const last = $derived(part.job?.mode === (doctor ? 'doctor' : 'live') ? part.job : null);
</script>

<section class="screen" aria-label={t(q.name)}>
  <div class="nav"><button class="word" onclick={() => part.go('result')}>‹ {t('Sonuç')}</button></div>
  <h2 tabindex="-1">{t(q.name)}</h2>
  <p class="what">{t(q.what)}</p>
  {#if no}
    <p class="no">{t(no.long, { n: part.loads.length })}</p>
    {#if no.fix}{@const [screen, name] = no.fix}<button class="primary wide" onclick={() => part.go(screen)}>{t(name)}</button>{/if}
  {:else if part.busy && last}
    <button class="stop" disabled={part.job?.stopping} onclick={() => part.stop()}><Icon name="stop" size={16} /> {t('Durdur')}</button>
    <p class="small" role="status">{partJobText(part.job)} {doctor ? t('Durdurursan o ana kadar çözülenler kalır.') : ''}</p>
  {:else}
    <p class="small">{@html rich(doctor ? t('ANSYS’te 10 dakikayı bulur, ayrıntılı parçada daha uzun sürer; **İTÜ VPN açık olmalı.**') : t('ANSYS önce parçayı bir kez birkaç yönde çözer, bir iki dakika sürer; **İTÜ VPN açık olmalı.**'))}</p>
    <button class="primary wide" disabled={part.busy || otherBusy} onclick={() => (doctor ? part.askDoctor() : part.tryLive())}>{t('Başlat')}</button>
    {#if otherBusy}<p class="small">{t('Hazır numunelerde bir çözüm sürüyor; bitince çözebilirsin.')}</p>
    {:else if part.busy}<p class="small">{t('Bu parçada başka bir hesap sürüyor; bitince başlatabilirsin.')}</p>
    {:else if last?.state === 'durduruldu'}<p class="small" role="status">{t('Hesap durduruldu.')}</p>
    {:else if last && partFailed(last)}<p class="err" role="alert">{partFailed(last)}</p>{/if}
  {/if}
  {#if part.error}<p class="err" role="alert">{tr(part.error)}</p>{/if}
</section>

<style>
  .what { font-size: 16px; line-height: 1.45; }
  .no { font-size: 15px; font-weight: 700; line-height: 1.45; color: var(--warn); }
  .stop { display: inline-flex; align-items: center; justify-content: center; gap: 6px; min-height: 50px; border-radius: 12px; font-size: 16px; font-weight: 700; }
</style>
