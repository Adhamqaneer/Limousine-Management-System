/* Selection is presentation state only; records come from the authenticated API. */
(() => {
  'use strict';

  const fields = Object.freeze([
    'owner_name',
    'owner_phone',
    'driver_name',
    'driver_phone',
    'vehicle_type',
    'manufacture_year',
    'chassis_number',
    'plate_number',
  ]);
  const extras = new Map();
  function register(labels = {}) {
    for (const [key, label] of Object.entries(labels)) {
      if (/^extra_[1-9][0-9]*$/.test(key)) extras.set(key, label);
    }
  }
  function columns(selected) {
    const validFields = selected.filter((name) => fields.includes(name) || extras.has(name));
    return [...new Set(validFields)];
  }
  function rows(
    vehicles,
    selected,
  ) {
    const names = columns(selected);
    return vehicles.map((vehicle) =>
      names.map((name) =>
        typeof vehicle[name] === 'string' && vehicle[name] !== '' ? vehicle[name] : '—',
      ),
    );
  }
  globalThis.HSpaceReport = Object.freeze({
    get fields() {
      return Object.freeze([...fields, ...extras.keys()]);
    },
    register,
    label: (key) => extras.get(key),
    columns,
    rows,
    landscape: (selected) => columns(selected).length > 4,
  });
})();
