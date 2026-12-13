'use strict';

// Archive IDs identify pictures, while a SceneHub position can own several pictures.
function createPositionIndex(items, archiveLinks) {
  const byId = new Map(items.map(item => [Number(item.id), item]));
  const bySource = new Map();
  const fold = value => String(value ?? '').normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase().trim();
  for (const item of items) {
    const source = String(item.metadata?.url || '').match(/^https?:\/\/[^/]+\/positions\/(\d+)\.html/i);
    const ids = new Set();
    if (source) {
      ids.add(Number(source[1]));
      for (const image of item.images || []) {
        const match = String(image.source_file_reference || '').match(/^images[\\/](\d+)\.(?:png|webp|jpe?g)$/i);
        if (match) {
          image.archiveId = Number(match[1]);
          ids.add(image.archiveId);
        }
      }
    }
    item.archiveIds = [...ids];
    for (const id of ids) bySource.set(id, item);
    item.similar = new Set();
    item.positionTitle = fold(item.name);
    const {similar_positions, ...metadata} = item.metadata || {};
    item.positionText = fold([item.name, item.description, item.source_key, item.source_record_id,
      ...ids, ...(item.tags || []), JSON.stringify(item.fields || {}), JSON.stringify(metadata),
      JSON.stringify(item.sources || []), ...(item.source_datasets || [])].join(' '));
  }
  for (const item of items) {
    for (const id of item.archiveIds) {
      const labels = item.metadata?.similar_positions;
      const targets = archiveLinks[id] || (Array.isArray(labels) ? labels : []).map(
        label => Number(String(label).match(/^Position (\d+)\./)?.[1]));
      for (const target of targets) {
        const related = bySource.get(target);
        if (!related || related === item) continue;
        item.similar.add(Number(related.id));
        related.similar.add(Number(item.id));
      }
    }
  }

  function matches(value, filter = 'all', relatedTo = null, server = []) {
    let query = fold(value).replace(/^positions?(?:\s*:\s*|$)/, '');
    if (query === 'unmapped' || query === 'mapped') {
      filter = query === 'mapped' ? 'used' : 'unused';
      query = '';
    }
    const anchor = byId.get(relatedTo);
    const exact = [], names = [], metadata = [], similar = [];
    const terms = query.split(/\s+/);
    const number = query.match(/^#?(\d+)$/);
    const results = new Map();
    for (const item of items) {
      if (anchor && !anchor.similar.has(Number(item.id))) continue;
      if (!query || item.positionTitle === query ||
          (number && (item.archiveIds.includes(+number[1]) || String(item.source_record_id) === number[1] ||
          (!item.archiveIds.length && item.id === +number[1])))) exact.push(item);
      else if (item.positionTitle.includes(query)) names.push(item);
      else if (terms.every(term => item.positionText.includes(term))) metadata.push(item);
    }
    if (query && !anchor) {
      for (const item of exact) {
        for (const id of item.similar) similar.push(byId.get(id));
      }
    }
    for (const item of [...exact, ...names, ...similar, ...metadata, ...server]) {
      if (!item || results.has(+item.id)) continue;
      const current = byId.get(+item.id) || item;
      if (filter === 'used' && !Number(current.mark_count)) continue;
      if (filter === 'unused' && Number(current.mark_count)) continue;
      results.set(+item.id, current);
    }
    return [...results.values()];
  }
  function lookup(value) {
    const query = fold(value).replace(/^positions?(?:\s*:\s*|$)/, '');
    if (!query) return;
    const number = query.match(/^#?(\d+)$/);
    return number ? bySource.get(Number(number[1])) : items.find(item => item.positionTitle === query);
  }
  return {byId, bySource, matches, lookup};
}

function requestedPositionImage(item, query) {
  const number = String(query).trim().match(/^(?:positions?\s*:\s*)?#?(\d+)$/i);
  if (number) return item.images?.find(image => image.image_url && image.archiveId === Number(number[1]));
}
