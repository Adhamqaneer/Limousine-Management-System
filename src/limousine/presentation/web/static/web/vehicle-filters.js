/* Exact facets of the authenticated list; no business data is persisted here. */
(() => {
  'use strict';

  const fields = Object.freeze(['owner_name', 'manufacture_year', 'vehicle_type']);
  const isCustomField = (key) => /^extra_[1-9][0-9]{0,9}$/.test(key);
  const filterKeys = (selected) => [...fields, ...Object.keys(selected).filter(isCustomField)];
  const trimText = (input) => (typeof input === 'string' ? input.trim() : '');
  function options(
    vehicles,
    field,
    language = 'en',
  ) {
    if (!fields.includes(field) && !isCustomField(field)) {
      return [];
    }
    const values = vehicles.map((vehicle) => trimText(vehicle[field]));
    const uniqueValues = new Set(values.filter(Boolean));
    return [...uniqueValues].sort((
      left,
      right,
    ) => left.localeCompare(
      right,
      language,
    ));
  }

  function apply(
    vehicles,
    selected,
  ) {
    const active = filterKeys(selected).filter((field) => trimText(selected[field]));
    return vehicles.filter((vehicle) =>
      active.every(
        (field) => trimText(vehicle[field]) === trimText(selected[field]),
      ),
    );
  }
  function reportHash(
    selected,
    query = '',
  ) {
    const params = new URLSearchParams();
    filterKeys(selected).forEach((field) => {
      if (trimText(selected[field])) {
        params.set(
          field,
          trimText(selected[field]),
        );
      }
    });
    if (query) {
      params.set(
        'q',
        query,
      );
    }
    return '#results?' + params.toString();
  }
  function reportScope(hash) {
    if (!hash) {
      return {
        filtered: false,
        valid: true,
        selected: {},
        query: '',
      };
    }
    const invalid = {
      filtered: true,
      valid: false,
      selected: {},
      query: '',
    };
    if (
      !hash.startsWith('#results?')
      || hash.length > 16000
    ) {
      return invalid;
    }
    const params = new URLSearchParams(hash.slice(9));
    const limits = {
      owner_name: 200,
      manufacture_year: 32,
      vehicle_type: 120,
      q: 2048,
    };
    for (const [key, parameterValue] of params) {
      if (isCustomField(key)) {
        limits[key] = 256;
      }
      if (
        !Object.hasOwn(
          limits,
          key,
        )
        ||
        params.getAll(key).length !== 1
        ||
        parameterValue.length > limits[key]
      ) {
        return invalid;
      }
    }
    return {
      filtered: true,
      valid: true,
      selected: Object.fromEntries(filterKeys(limits).map((field) => [field, params.get(field) || ''])),
      query: params.get('q') || '',
    };
  }
  globalThis.HSpaceVehicleFilters = Object.freeze({
    fields,
    options,
    apply,
    reportHash,
    reportScope,
  });
})();
