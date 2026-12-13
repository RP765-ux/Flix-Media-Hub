(() => {
  'use strict';
  let pageZoom = 1;
  window.pmcPageZoom = (factor) => {
    pageZoom = Math.round(Math.max(.65, Math.min(1.6, factor ? pageZoom * factor : 1)) * 100) / 100;
    document.body.style.zoom = String(pageZoom);
    window.dispatchEvent(new Event('resize'));
    requestAnimationFrame(() => window.pmcSyncVideoGeometry?.());
  };
  window.addEventListener('wheel', event => {
    if (!event.ctrlKey || !event.deltaY) return;
    event.preventDefault();
    window.pmcPageZoom(event.deltaY < 0 ? 1.1 : 1 / 1.1);
  }, {passive: false, capture: true});
  window.addEventListener('keydown', event => {
    if (!event.ctrlKey || !['+', '=', '-', '0'].includes(event.key)) return;
    event.preventDefault();
    window.pmcPageZoom(event.key === '0' ? 0 : event.key === '-' ? 1 / 1.1 : 1.1);
  }, true);
  const settings = document.querySelector('#previewSettingsView');
  const collections = document.querySelector('#customLibrariesSection');
  const heading = collections.querySelector('h2');
  heading.textContent = 'Collections';
  const actions = document.createElement('div');
  actions.className = 'collection-actions';
  actions.innerHTML = '<button type="button" class="secondary-btn" id="editCollectionsBtn" aria-label="Edit collections" aria-pressed="false">✎</button><button type="button" class="primary-btn" id="addCollectionBtn" aria-expanded="false">＋ Add library</button>';
  heading.parentElement.before(actions);
  const form = document.querySelector('#createCustomLibraryForm');
  const editor = document.createElement('section');
  editor.id = 'collectionEditor';
  editor.hidden = true;
  const formPanel = document.createElement('section');
  formPanel.id = 'collectionCreatePanel';
  formPanel.hidden = true;
  const cancel = document.createElement('button');
  cancel.type = 'button';
  cancel.className = 'secondary-btn';
  cancel.textContent = 'Cancel';
  form.before(formPanel, editor);
  formPanel.append(form, cancel);
  editor.append(collections.querySelector('.custom-library-layout-tools'),
    collections.querySelector('.custom-library-random-controls'),
    collections.querySelector('.folder-library-import'));
  document.querySelector('#customLibrariesCollapseBtn').hidden = true;
  // Always show the library list on entry, including previously collapsed layouts.
  document.querySelector('#customLibrariesContent').hidden = false;
  document.querySelector('#customLibrariesContent').style.removeProperty('display');
  try { localStorage.setItem('scenehub-custom-libraries-collapsed-v1', '0'); } catch (_) {}
  function closeCreate() {
    formPanel.hidden = true;
    document.querySelector('#addCollectionBtn').setAttribute('aria-expanded', 'false');
  }
  document.querySelector('#addCollectionBtn').addEventListener('click', () => {
    formPanel.hidden = !formPanel.hidden;
    document.querySelector('#addCollectionBtn').setAttribute('aria-expanded', String(!formPanel.hidden));
    if (!formPanel.hidden) document.querySelector('#customLibraryName').focus();
  });
  cancel.addEventListener('click', closeCreate);
  document.querySelector('#editCollectionsBtn').addEventListener('click', event => {
    editor.hidden = !editor.hidden;
    collections.classList.toggle('is-editing', !editor.hidden);
    event.currentTarget.setAttribute('aria-pressed', String(!editor.hidden));
  });
  document.querySelector('#customLibraryEmpty').textContent = 'No libraries yet.';
  const grid = document.querySelector('#customLibraryGrid');
  new MutationObserver(() => {
    // The existing create handler clears the name only after a successful save.
    if (!formPanel.hidden && !document.querySelector('#customLibraryName').value) closeCreate();
  }).observe(grid, {childList: true});

  settings.querySelector('h1').textContent = 'Settings';
  const panels = [...settings.querySelectorAll(':scope > section.metadata-panel')];
  for (const panel of panels) {
    const title = panel.querySelector('h2');
    if (!title) continue;
    const group = document.createElement('details');
    group.className = 'settings-group';
    const summary = document.createElement('summary');
    summary.textContent = title.textContent.replace('Shorts / Reels defaults', 'Shorts');
    panel.before(group);
    group.append(summary, panel);
    title.hidden = true;
    // Preserve dynamically hidden panels such as native performance controls.
    const visibility = () => { group.hidden = panel.hidden; };
    new MutationObserver(visibility).observe(panel, {attributes: true, attributeFilter: ['hidden']});
    visibility();
  }
  const shortsPanel = settings.querySelector('#shortsMinClipSeconds').closest('.metadata-panel');
  const layoutControl = document.createElement('label');
  layoutControl.className = 'shorts-layout-setting';
  layoutControl.innerHTML = '<span>Shorts layout</span><select id="shortsLayoutSelect"><option value="original">Original — fits video shape</option><option value="portrait">Portrait — full video, no cropping</option><option value="portrait-v2">Portrait v2 — larger, full video</option><option value="portrait-v3">Portrait v3 — larger, fits each video</option></select>';
  shortsPanel.querySelector('.metadata-config-grid').prepend(layoutControl);
  const picker = document.querySelector('#shortsLayoutSelect');
  let saved = 'original';
  try { saved = localStorage.getItem('scenehub-shorts-layout') || saved; } catch (_) {}
  picker.value = [...picker.options].some(option => option.value === saved) ? saved : 'original';
  const applyLayout = () => {
    document.documentElement.dataset.shortsLayout = picker.value;
    try { localStorage.setItem('scenehub-shorts-layout', picker.value); } catch (_) {}
    window.dispatchEvent(new Event('resize'));
  };
  picker.addEventListener('change', applyLayout);
  applyLayout();
  const shortsView = document.querySelector('#shortsView');
  function fitPortraitHeight() {
    if (shortsView.hidden) return;
    const stage = document.querySelector('#shortsPlayer');
    const available = Math.max(180, (window.innerHeight - Math.max(0, stage.getBoundingClientRect().top) - 18) / pageZoom);
    document.querySelector('#shortsLayout').style.setProperty('--portrait-available-height', available + 'px');
  }
  window.addEventListener('resize', fitPortraitHeight);
  new MutationObserver(fitPortraitHeight).observe(shortsView, {attributes: true, attributeFilter: ['hidden']});
  new MutationObserver(fitPortraitHeight).observe(document.documentElement,
    {attributes: true, attributeFilter: ['data-scenehub-skin', 'data-shorts-layout']});
  fitPortraitHeight();

})();
