'use strict';

// Project only fields already returned by the authenticated library route.
function catalogHealth(movies, series, episodeOnly) {
  const normalize = value => String(value || '').normalize('NFKC').toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
  const parents = new Map(movies.map(movie => [movie.id, movie]));
  const records = [];
  const groups = new Map();
  function add(record, key) {
    records.push(record);
    if (!key) return;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(record);
  }
  function missing(fields) {
    return Object.entries(fields).filter(([, value]) => !String(value ?? '').trim()).map(([name]) => name);
  }
  for (const movie of movies) {
    if (episodeOnly.has(movie.id)) continue;
    const title = normalize(movie.title);
    add({kind:'Movie', id:movie.id, movieId:movie.id, title:movie.title, year:movie.year,
      plot:movie.plot, genres:movie.genres, director:normalize(movie.director),
      artwork:movie.poster_generation_needed === false, issues:missing({synopsis:movie.plot, year:movie.year, genre:movie.genres})},
      title && 'movie:' + title);
  }
  for (const show of series) for (const season of show.seasons) for (const ep of season.episodes) {
    const parent = parents.get(ep.movie_id);
    const showName = normalize(show.title);
    const coordinate = 'S' + String(season.number).padStart(2,'0') + 'E' + String(ep.episode).padStart(2,'0');
    add({kind:'Episode', id:ep.id, movieId:ep.movie_id, title:[show.title,coordinate,ep.title].filter(Boolean).join(' · '),
      episodeTitle:normalize(ep.title), plot:ep.plot, genres:ep.genres,
      artwork:parent?.poster_generation_needed === false, issues:missing({title:ep.title,synopsis:ep.plot,genre:ep.genres})},
      showName && JSON.stringify([showName,season.number,ep.episode]));
  }
  // Partition by corroborating fields. Never imply that an entire mixed group matches its strongest pair.
  const candidates = [];
  function group(rows, keyFor, reason, level) {
    const partitions = new Map();
    for (const row of rows) {
      const key = keyFor(row);
      if (!key) continue;
      if (!partitions.has(key)) partitions.set(key, []);
      partitions.get(key).push(row);
    }
    for (const members of partitions.values()) if (members.length > 1)
      candidates.push({members, reason, level});
  }
  for (const rows of groups.values()) {
    if (rows.length < 2) continue;
    if (rows[0].kind === 'Episode') {
      group(rows, () => 'all', 'Matching series title, season and episode number', 'Possible duplicate');
      group(rows, r => r.episodeTitle, 'Series, episode coordinates and episode title match', 'Likely duplicate');
    } else {
      group(rows, () => 'all', 'Normalized title alone matches', 'Similar title, insufficient evidence');
      group(rows, r => r.year, 'Title and release year match', 'Possible duplicate');
      group(rows, r => r.year && r.director && JSON.stringify([r.year,r.director]), 'Title, release year and director match', 'Likely duplicate');
    }
  }
  return {records,candidates};
}
