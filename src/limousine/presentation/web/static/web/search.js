/* Presentation-only ranking of authenticated vehicle and attachment lists. */
(() => {
  'use strict';

  function normalize(value) {
    return String(value ?? '')
      .normalize('NFKD')
      .replace(
        /\p{M}/gu,
        '',
      )
      .replace(
        /ـ/g,
        '',
      )
      .replace(
        /ى/g,
        'ي',
      )
      .replace(
        /[٠-٩]/g,
        (c) => String(c.charCodeAt(0) - 1632),
      )
      .replace(
        /[۰-۹]/g,
        (c) => String(c.charCodeAt(0) - 1776),
      )
      .toLowerCase()
      .trim()
      .replace(
        /\s+/g,
        ' ',
      );
  }
  // Adjacent transpositions count as one typo, in addition to insertion/deletion/substitution.
  function distance(
    source,
    target,
  ) {
    let previous = Array.from(
      { length: target.length + 1 },
      (
        _,
        targetIndex,
      ) => targetIndex,
    );
    let twoRowsBack;
    for (let sourceIndex = 1; sourceIndex <= source.length; sourceIndex++) {
      const row = [sourceIndex];
      for (let targetIndex = 1; targetIndex <= target.length; targetIndex++) {
        row[targetIndex] = Math.min(
          row[targetIndex - 1] + 1,
          previous[targetIndex] + 1,
          previous[targetIndex - 1] + (source[sourceIndex - 1] !== target[targetIndex - 1]),
        );
        if (
          sourceIndex > 1
          && targetIndex > 1
          && source[sourceIndex - 1] === target[targetIndex - 2]
          && source[sourceIndex - 2] === target[targetIndex - 1]
        ) {
          row[targetIndex] = Math.min(
            row[targetIndex],
            twoRowsBack[targetIndex - 2] + 1,
          );
        }
      }
      twoRowsBack = previous;
      previous = row;
    }
    return previous[target.length];
  }
  const compactPlate = (value) => normalize(value).replace(
    /[\s\-–—]/g,
    '',
  );
  const wordsIn = (value) => value.match(/[\p{L}\p{N}]+/gu) || [];
  const queryWords = (query) => query.length <= 160 ? wordsIn(query) : [];

  function scoreWords(
    tokens,
    text,
    words,
    plate = '',
  ) {
    let score = 0;
    for (const token of tokens) {
      if (
        words.includes(token)
        || plate === token
      ) {
        continue;
      }
      if (
        text.includes(token)
        || plate.includes(token)
      ) {
        score += 1;
        continue;
      }
      // Never guess numeric tokens or short words.
      if (
        /\p{N}/u.test(token)
        || token.length < 4
      ) {
        return Infinity;
      }
      const limit = token.length >= 8 ? 2 : 1;
      const best = Math.min(
        ...words
          .filter((word) => (
            !/\p{N}/u.test(word)
            && Math.abs(word.length - token.length) <= limit
          ))
          .map((word) => distance(
            token,
            word,
          )),
        Infinity,
      );
      if (best > limit) {
        return Infinity;
      }
      score += 10 + best;
    }
    return score;
  }

  function byScore(
    first,
    second,
  ) {
    return first.score - second.score || first.index - second.index;
  }

  function searchNames(
    names,
    input,
  ) {
    const query = normalize(input);
    if (!query) {
      return names.map((
        _,
        index,
      ) => index);
    }
    const tokens = queryWords(query);
    if (!tokens.length) {
      return [];
    }
    const ranked = [];
    names.forEach((
      name,
      index,
    ) => {
      const text = normalize(name);
      const score = scoreWords(
        tokens,
        text,
        wordsIn(text),
      );
      if (Number.isFinite(score)) {
        ranked.push({
          index,
          score: text === query ? -1 : score,
        });
      }
    });
    return ranked.sort(byScore).map((item) => item.index);
  }

  const cache = new WeakMap();
  function prepared(vehicle) {
    let data = cache.get(vehicle);
    if (
      !data
      ||
      data.rawType !== vehicle.vehicle_type
      ||
      data.rawPlate !== vehicle.plate_number
    ) {
      const type = normalize(vehicle.vehicle_type),
        plate = normalize(vehicle.plate_number);
      data = {
        rawType: vehicle.vehicle_type,
        rawPlate: vehicle.plate_number,
        type,
        plate,
        words: wordsIn(type),
      };
      cache.set(
        vehicle,
        data,
      );
    }
    return data;
  }
  function search(
    vehicles,
    input,
  ) {
    const query = normalize(input);
    if (!query) {
      return vehicles.slice();
    }
    const tokens = queryWords(query);
    if (!tokens.length) {
      return [];
    }
    const ranked = [];
    vehicles.forEach((
      vehicle,
      index,
    ) => {
      const { type, plate, words } = prepared(vehicle);
      const extraMatch = Object.keys(vehicle).some((key) =>
        key.startsWith('extra_') && normalize(vehicle[key]).includes(query),
      );
      if (/^[\d\s\-–—]+$/.test(query)) {
        const needle = compactPlate(query),
          haystack = compactPlate(plate);
        if (
          needle
          && (haystack.includes(needle) || extraMatch)
        ) {
          ranked.push({
            vehicle,
            score: haystack === needle ? -1 : 0,
            index,
          });
        }
        return;
      }
      let score = scoreWords(
        tokens,
        type,
        words,
        plate,
      );
      if (extraMatch && !Number.isFinite(score)) score = 100;
      if (Number.isFinite(score)) {
        if (
          type === query
          ||
          plate === query
          ||
          compactPlate(plate) === compactPlate(query)
        ) {
          score = -1;
        }
        ranked.push({
          vehicle,
          score,
          index,
        });
      }
    });
    return ranked
      .sort(byScore)
      .map((item) => item.vehicle);
  }
  globalThis.HSpaceSearch = Object.freeze({
    search,
    searchNames,
    normalize,
  });
})();
