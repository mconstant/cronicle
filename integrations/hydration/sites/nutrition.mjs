// Each tool is separately enabled by the owner's private Site configuration.
export const nutrition = (() => {
  const uuid = { type: 'string', format: 'uuid' };
  const date = { type: 'string', format: 'date' };
  const string = (maxLength) => ({ type: 'string', minLength: 1, maxLength });
  const quantity = { type: 'number', exclusiveMinimum: 0, maximum: 100000 };
  const object = (properties, required = Object.keys(properties)) => ({
    type: 'object',
    properties,
    required,
    additionalProperties: false
  });
  // Kept in sync with the pinned diary registry by the combined transport evaluation.
  const codes = [
    'energy',
    'protein',
    'carbohydrate',
    'fat',
    'fibre',
    'sugars',
    'added_sugars',
    'starch',
    'saturated_fat',
    'monounsaturated_fat',
    'polyunsaturated_fat',
    'trans_fat',
    'omega3_ala',
    'omega3_epa',
    'omega3_dha',
    'cholesterol',
    'sodium',
    'potassium',
    'calcium',
    'magnesium',
    'phosphorus',
    'iron',
    'zinc',
    'copper',
    'manganese',
    'selenium',
    'iodine',
    'vitamin_a',
    'vitamin_b1',
    'vitamin_b2',
    'vitamin_b3',
    'vitamin_b5',
    'vitamin_b6',
    'vitamin_b7',
    'vitamin_b9',
    'vitamin_b12',
    'vitamin_c',
    'vitamin_d',
    'vitamin_e',
    'vitamin_k',
    'water',
    'alcohol',
    'caffeine',
    'creatine'
  ];
  const nutrientValue = { type: 'number', minimum: 0, maximum: 100000 };
  const nutrientMap = (value) => ({
    type: 'object',
    propertyNames: { enum: codes },
    additionalProperties: value
  });
  const nutrients = nutrientMap(nutrientValue);
  const field_evidence = nutrientMap(
    object(
      {
        state: {
          enum: [
            'confirmed',
            'sourced',
            'estimated',
            'partial',
            'unknown',
            'not_applicable',
            'declared_zero',
            'trace'
          ]
        },
        source: string(120),
        method: string(120),
        confidence: { enum: ['low', 'medium', 'high'] },
        low: nutrientValue,
        high: nutrientValue
      },
      ['state', 'source', 'method', 'confidence']
    )
  );
  const consumption_time = object({
    local_time: { type: 'string', pattern: '^([01][0-9]|2[0-3]):[0-5][0-9]$' },
    timezone: string(100),
    approximate: { type: 'boolean' },
    reported: string(120)
  });
  const snapshot = object(
    {
      name: string(200),
      basis: { enum: ['serving', 'ml', 'g'] },
      nutrients,
      allow_usda_reference: { type: 'boolean' },
      field_evidence
    },
    ['name', 'basis', 'nutrients']
  );
  const ingredient = object({
    name: string(120),
    mass_g: quantity,
    water_g_per_100g: { type: 'number', minimum: 0, maximum: 100 }
  });
  const composition = object({
    yield_ml: quantity,
    ingredients: { type: 'array', minItems: 1, maxItems: 24, items: ingredient }
  });
  const drink = object(
    {
      kind: { enum: ['plain_water', 'mixed'] },
      consumed_ml: quantity,
      composition,
      contains_caffeine: { type: 'boolean' },
      contains_alcohol: { type: 'boolean' },
      water_fraction: { type: 'number', minimum: 0, maximum: 1 }
    },
    ['kind', 'consumed_ml']
  );
  const item = object(
    {
      amount: quantity,
      unit: string(64),
      food_id: uuid,
      recipe_id: uuid,
      snapshot,
      reported: string(400),
      assumptions: { type: 'string', maxLength: 400 },
      provenance: string(400),
      confidence: { enum: ['low', 'medium', 'high'] },
      portion_estimated: { type: 'boolean' },
      portion_range: object({ low: nutrientValue, high: quantity }),
      drink,
      consumption_time
    },
    ['amount', 'unit', 'reported', 'assumptions', 'provenance', 'confidence']
  );
  const entry = {
    request_id: uuid,
    record_id: uuid,
    diary_date: date,
    meal_slot: string(32),
    consumption_time,
    items: { type: 'array', minItems: 1, maxItems: 32, items: item }
  };
  const revision = { type: 'integer', minimum: 1, maximum: 2147483646 };
  const entryRequired = ['request_id', 'record_id', 'diary_date', 'meal_slot', 'items'];
  const period = { request_id: uuid, diary_date: date, timezone: string(64) };
  const adjustment = { ...period, record_id: uuid, expected_revision: revision, preview_hash: string(64) };
  const dose = { ...period, record_id: uuid, supplement_id: uuid, label_hash: string(64),
    taken_at: string(40), amount: quantity, unit: string(20) };
  const definitions = {
    search_supplements: [object({ request_id: uuid, query: string(120) }),
      'Find native supplement products. Verify the exact product, serving and ingredients before logging.'],
    log_supplement: [object(dose),
      'Record a confirmed supplement dose in the exact label unit. Include the label hash and timestamp with offset.'],
    revise_supplement: [object({ ...dose, expected_revision: revision }),
      'Correct a native dose on its original date at the verified revision.'],
    undo_supplement: [object({ request_id: uuid, record_id: uuid, expected_revision: revision }),
      'Undo a verified supplement intake at its current revision.'],
    get_nutrition_targets: [
      object(period),
      'Read base and effective targets, expenditure, weekly readiness and adjustment preview. Use a local date and IANA timezone.'
    ],
    get_nutrition_trends: [
      object({ ...period, days: { type: 'integer', minimum: 1, maximum: 28 } }),
      'Read completed calendar days immediately before diary_date with completeness, hydration, caffeine and trend weight.'
    ],
    apply_nutrition_adjustment: [
      object(adjustment),
      'Apply the exact eligible preview after separate owner approval. Use the returned record_id and revision.'
    ],
    rollback_nutrition_adjustment: [
      object({ ...adjustment, target_request_id: uuid }),
      'Restore the last adjustment prospectively after separate approval and a fresh preview.'
    ],
    search_foods: [
      object({ request_id: uuid, query: string(120), source: { enum: ['catalogue', 'usda', 'recipes'] } }, [
        'request_id',
        'query'
      ]),
      'Search by barcode, exact product, ingredients, USDA or owner recipes. Check caffeine_reference separately even with no items. Verify preparation, formula, serving and match before use. Never assume zero or reuse a dose for a different product. Poll the original request for its result.'
    ],
    preview_nutrition_enrichment: [
      object(
        {
          request_id: uuid,
          query: string(120),
          name: string(200),
          brand: string(120),
          food_id: uuid,
          recipe_id: uuid,
          source: { enum: ['catalogue', 'usda', 'recipes'] },
          captured_from: string(100),
          basis: { enum: ['serving', 'g', 'ml'] },
          known_nutrients: nutrients
        },
        ['request_id', 'query', 'name', 'basis', 'known_nutrients']
      ),
      'Preview missing fields for an unsaved component using one exact food_id or recipe_id selected from search_foods. Send the catalogue name, serving basis and capturedFrom for serving/recipe matches. Review evidence and conflicts before logging.'
    ],
    log_meal: [
      object(entry, entryRequired),
      'Queue one food or meal the owner already consumed. In authorized diary AUTO, a clear intake report is enough to log it. Otherwise require approval. Each item has one food_id, recipe_id or snapshot. In a custom snapshot set allow_usda_reference only for an authorized estimate of a known unbranded food in its exact preparation and g/mL basis. Capture all supported nutrients with evidence per original basis. Supply the consumed amount once and local consumption_time when known.'
    ],
    log_beverage: [
      object(entry, entryRequired),
      'Queue one beverage the owner already consumed in the drinks slot. In authorized diary AUTO, a clear intake report is enough to log it. Otherwise require approval. Supply actual consumed_ml. For a cumulative update use revise_entry on the existing record. Include supported nutrients and evidence, with caffeine in mg per declared basis. Record water content separately from consumed volume.'
    ],
    get_nutrition_status: [
      object({ request_id: uuid }),
      'Look up the original request UUID for its receipt or authorized read result.'
    ],
    get_nutrition_day: [
      object(
        {
          request_id: uuid,
          diary_date: date,
          offset: { type: 'integer', minimum: 0, maximum: 1000000 },
          expected_day_version: string(64)
        },
        ['request_id', 'diary_date']
      ),
      'Read combined totals, field coverage, numeric caffeine and unresolved sources, water, times and one page of entries. Use next_offset with a new request to continue.'
    ],
    revise_entry: [
      object({ ...entry, expected_revision: revision, correct_from_date: date }, [...entryRequired, 'expected_revision']),
      'Replace the complete record at the expected revision. For cumulative intake send the new total. A date move requires explicit owner correction and correct_from_date equal to the stored date.'
    ],
    enrich_nutrition_entry: [
      object(
        {
          request_id: uuid,
          record_id: uuid,
          expected_revision: revision,
          diary_date: date,
          changes: {
            type: 'array',
            minItems: 1,
            maxItems: 32,
            items: object({ entry_id: uuid, nutrients, field_evidence })
          }
        },
        ['request_id', 'record_id', 'expected_revision', 'changes']
      ),
      'Add missing, evidenced nutrients in place at the expected revision. Each change uses the existing component ID and its original nutrition basis. Read every affected value back.'
    ],
    rollback_nutrition_enrichment: [
      object({ request_id: uuid, record_id: uuid, expected_revision: revision, target_request_id: uuid }),
      'Conditionally undo one enrichment at its exact resulting revision using the stored before-image.'
    ],
    remove_entry: [
      object({ request_id: uuid, record_id: uuid, expected_revision: revision }),
      'Remove one connector record at the expected revision.'
    ]
  };
  const reads = new Set([
    'search_supplements',
    'get_nutrition_targets',
    'get_nutrition_trends',
    'search_foods',
    'preview_nutrition_enrichment',
    'get_nutrition_day',
    'get_nutrition_status'
  ]);
  const allowed = (env, name) =>
    Boolean(
      env.NUTRITION_POLLER_TOKEN &&
        env.NUTRITION_POLLER_TOKEN !== env.WATER_POLLER_TOKEN &&
        (env.NUTRITION_TOOLS ?? '')
          .split(',')
          .map((s) => s.trim())
          .includes(name)
    );
  const recognizes = (name) => Object.hasOwn(definitions, name);
  function valid(s, v) {
    if (s.type === 'boolean') return typeof v === 'boolean';
    if (s.enum) return s.enum.includes(v);
    if (s.type === 'object')
      return (
        v &&
        typeof v === 'object' &&
        !Array.isArray(v) &&
        (s.required ?? []).every((k) => Object.hasOwn(v, k)) &&
        Object.entries(v).every(([k, value]) => {
          if (s.propertyNames && !valid(s.propertyNames, k)) return false;
          const prop = Object.hasOwn(s.properties ?? {}, k) ? s.properties[k] : s.additionalProperties;
          return prop && valid(prop, value);
        })
      );
    if (s.type === 'array')
      return (
        Array.isArray(v) &&
        v.length >= s.minItems &&
        v.length <= s.maxItems &&
        v.every((x) => valid(s.items, x))
      );
    if (s.type === 'string') {
      if (typeof v !== 'string' || v.length < (s.minLength ?? 0) || v.length > (s.maxLength ?? 128))
        return false;
      if (s.pattern && !new RegExp(s.pattern).test(v)) return false;
      if (s.format === 'uuid')
        return /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(v);
      if (s.format === 'date')
        return (
          /^\d{4}-\d\d-\d\d$/.test(v) && !isNaN(Date.parse(v)) && new Date(v).toISOString().slice(0, 10) === v
        );
      return true;
    }
    return (
      Number.isFinite(v) &&
      (s.type !== 'integer' || Number.isInteger(v)) &&
      v >= (s.minimum ?? -Infinity) &&
      v > (s.exclusiveMinimum ?? -Infinity) &&
      v <= s.maximum
    );
  }
  function canonical(value) {
    if (Array.isArray(value)) return value.map(canonical);
    if (!value || typeof value !== 'object') return value;
    return Object.fromEntries(
      Object.keys(value)
        .sort()
        .map((k) => [k, canonical(value[k])])
    );
  }
  const sql = (env, query, ...args) => env.DB.prepare(query).bind(...args);
  function maintenance(env, now) {
    return [
      sql(env, 'DELETE FROM nutrition_jobs WHERE purge_at<=?', now),
      sql(
        env,
        `UPDATE nutrition_jobs SET payload=NULL,result=NULL,lease_id=NULL,
        state=CASE WHEN state='read_back_verified' THEN 'result_expired' WHEN attempts=0 AND state='queued' THEN 'expired' ELSE 'needs_review' END
        WHERE (payload IS NOT NULL OR result IS NOT NULL) AND (expires_at<=? OR (state IN ('queued','diary_recorded') AND attempts>=5 AND available_at<=?))`,
        now,
        now
      )
    ];
  }
  const error = (msg) => ({ isError: true, content: [{ type: 'text', text: msg }] });
  const success = (data) => ({
    structuredContent: data,
    content: [{ type: 'text', text: JSON.stringify(data) }]
  });
  function receipt(row) {
    if (!row) return { state: 'unknown' };
    const { request_id, operation, state, record_id, revision, recorded_at, verified_at, result } = row;
    return {
      request_id,
      operation,
      state,
      record_id,
      revision,
      recorded_at,
      verified_at,
      healthkit: 'unverified',
      ...(result ? { result: JSON.parse(result) } : {})
    };
  }
  async function call(env, { name, arguments: args }, now, repair = false) {
    if (!allowed(env, name) || !valid(definitions[name][0], args))
      return error('Tool unavailable or invalid arguments.');
    const owner = env.WATER_OWNER_ID;
    const select = sql(
      env,
      'SELECT * FROM nutrition_jobs WHERE owner=? AND request_id=?',
      owner,
      args.request_id
    );
    const cmds = maintenance(env, now);
    if (name === 'get_nutrition_status') {
      const batch = await env.DB.batch([...cmds, select]);
      const row = batch.at(-1).results[0];
      return success(
        receipt(
          row && (!repair || row.repair_date === env.NUTRITION_REPAIR_DATE) && allowed(env, row.operation)
            ? row
            : null
        )
      );
    }
    if (
      (name === 'preview_nutrition_enrichment' &&
        [args.food_id, args.recipe_id].filter(Boolean).length !== 1) ||
      args.items?.some((i) => [i.snapshot, i.food_id, i.recipe_id].filter(Boolean).length !== 1) ||
      (name === 'log_beverage' &&
        (args.meal_slot !== 'drinks' || args.items.length !== 1 || !args.items[0].drink)) ||
      (args.meal_slot === 'drinks' && args.items.some((i) => !i.drink))
    )
      return error('Specify the food source and consumed beverage portion.');
    if (args.timezone && args.timezone !== env.NUTRITION_TIMEZONE)
      return error('Use the configured nutrition timezone.');
    if (args.diary_date) {
      const defaultZone = args.consumption_time?.timezone || env.NUTRITION_TIMEZONE || 'UTC';
      const zones = new Set((args.items ?? []).map((item) => item.consumption_time?.timezone ?? defaultZone));
      if (!zones.size || args.consumption_time) zones.add(defaultZone);
      for (const timeZone of zones) {
        if (!/^[A-Za-z][A-Za-z0-9_+/-]*$/.test(timeZone)) return error('Use an IANA consumption timezone.');
        try {
          const today = new Intl.DateTimeFormat('en-CA', {
            timeZone,
            year: 'numeric',
            month: '2-digit',
            day: '2-digit'
          }).format(now);
          if (args.diary_date > today) return error('Choose a consumed local calendar date.');
        } catch {
          return error('Use an IANA consumption timezone.');
        }
      }
    }
    const payload = JSON.stringify(canonical(args));
    if (new TextEncoder().encode(payload).length > 32768)
      return error('Split this request into smaller meals.');
    const bytes = new TextEncoder();
    const key = await crypto.subtle.importKey(
      'raw',
      bytes.encode(env.WATER_REPLAY_KEY),
      { name: 'HMAC', hash: 'SHA-256' },
      false,
      ['sign']
    );
    const digest = await crypto.subtle.sign('HMAC', key, bytes.encode(name + '\n' + payload));
    const tag = Array.from(new Uint8Array(digest), (n) => n.toString(16).padStart(2, '0')).join('');
    const expiry = now + Number(env.WATER_QUEUE_TTL_SECONDS) * 1000;
    const insert = sql(
      env,
      `INSERT INTO nutrition_jobs(owner,request_id,operation,payload_tag,payload,record_id,available_at,expires_at,purge_at,repair_date)
      SELECT ?,?,?,?,?,?,?,?,?,? WHERE (SELECT COUNT(*) FROM nutrition_jobs)<512 ON CONFLICT DO NOTHING`,
      owner,
      args.request_id,
      name,
      tag,
      payload,
      args.record_id ?? null,
      now,
      expiry,
      now + 7 * 86400000,
      repair ? env.NUTRITION_REPAIR_DATE : null
    );
    const batch = await env.DB.batch([...cmds, insert, select]);
    const row = batch.at(-1).results[0];
    if (!row || row.payload_tag !== tag || (repair && row.repair_date !== env.NUTRITION_REPAIR_DATE))
      return error('Request conflict or queue full. Retain the original UUID.');
    return success(receipt(row));
  }
  const response = (body, status = 200) =>
    Response.json(body, { status, headers: { 'cache-control': 'no-store' } });
  async function service(env, path, body, now) {
    const owner = env.WATER_OWNER_ID;
    const commands = maintenance(env, now);
    if (path.endsWith('/claim') && valid(object({}), body)) {
      const ops = Object.keys(definitions).filter((k) => allowed(env, k));
      if (!ops.length) {
        await env.DB.batch(commands);
        return response({ job: null });
      }
      const cmd = sql(
        env,
        `UPDATE nutrition_jobs SET lease_id=?,available_at=min(expires_at,?),attempts=attempts+1
        WHERE owner=? AND request_id=(SELECT request_id FROM nutrition_jobs WHERE owner=? AND operation IN (${ops.map(() => '?').join(',')})
        AND (repair_date IS NULL OR repair_date=?) AND state IN ('queued','diary_recorded') AND available_at<=? AND expires_at>? AND attempts<5 ORDER BY available_at,rowid LIMIT 1)
        RETURNING request_id,operation,state,payload,lease_id,available_at AS lease_until,expires_at`,
        crypto.randomUUID(),
        now + 60000,
        owner,
        owner,
        ...ops,
        env.NUTRITION_REPAIR_TOKEN ? (env.NUTRITION_REPAIR_DATE ?? null) : null,
        now,
        now + 20000
      );
      const r = await env.DB.batch([...commands, cmd]);
      const job = r.at(-1).results[0];
      return response({ job: job ? { ...job, payload: JSON.parse(job.payload) } : null });
    }
    if (!path.endsWith('/ack') || !valid(uuid, body?.request_id) || !valid(uuid, body?.lease_id))
      return response({ error: 'Invalid acknowledgment' }, 400);
    const { outcome, result, revision: rev, operation } = body;
    if (!recognizes(operation) || !allowed(env, operation)) return response({ error: 'Forbidden' }, 403);
    const read = reads.has(operation);
    const verified = outcome === 'read_back_verified';
    const recorded = outcome === 'diary_recorded';
    const encoded = read && verified ? JSON.stringify(result) : null;
    if (
      !(verified || recorded || ['retry', 'failed', 'needs_review', 'conflict'].includes(outcome)) ||
      (recorded && read) ||
      (verified && read && (!encoded || new TextEncoder().encode(encoded).length > 100000)) ||
      (!read && (verified || recorded) && !valid(revision, rev))
    )
      return response({ error: 'Invalid outcome' }, 400);
    const phase = body.phase;
    if (
      !['queued', 'diary_recorded'].includes(phase) ||
      (recorded && phase !== 'queued') ||
      (verified && phase !== (read ? 'queued' : 'diary_recorded'))
    ) {
      return response({ error: 'Invalid receipt phase' }, 400);
    }
    const again = recorded || outcome === 'retry';
    const cmd = sql(
      env,
      `UPDATE nutrition_jobs SET state=CASE WHEN ?='retry' THEN state WHEN ?='failed' AND (attempts>1 OR state='diary_recorded') THEN 'needs_review' ELSE ? END,
      recorded_at=coalesce(recorded_at,?),verified_at=coalesce(verified_at,?),revision=coalesce(?,revision),result=?,payload=CASE WHEN ? THEN payload ELSE NULL END,
      lease_id=NULL,attempts=CASE WHEN ? THEN 0 ELSE attempts END,available_at=?
      WHERE owner=? AND request_id=? AND operation=? AND state=? AND lease_id=? AND available_at>? AND expires_at>? RETURNING state`,
      outcome,
      outcome,
      outcome,
      recorded ? now : null,
      verified ? now : null,
      rev ?? null,
      encoded,
      Number(again),
      Number(recorded),
      now + (outcome === 'retry' ? 5000 : 0),
      owner,
      body.request_id,
      operation,
      phase,
      body.lease_id,
      now,
      now
    );
    const r = await env.DB.batch([...commands, cmd]);
    return r.at(-1).results.length
      ? response({ state: r.at(-1).results[0].state })
      : response({ error: 'Lease is no longer current' }, 409);
  }
  return {
    recognizes,
    async repair(env, body, now) {
      const ops = [
        'get_nutrition_day',
        'get_nutrition_status',
        'search_foods',
        'enrich_nutrition_entry'
      ].filter((op) => allowed(env, op));
      if (body?.name === 'capabilities')
        return response(
          success({
            version: '1',
            site_version: '1.17.0',
            owner_id: env.WATER_OWNER_ID,
            timezone: env.NUTRITION_TIMEZONE || 'UTC',
            diary_date: env.NUTRITION_REPAIR_DATE,
            tools: ops
          })
        );
      if (
        !ops.includes(body?.name) ||
        (['get_nutrition_day', 'enrich_nutrition_entry'].includes(body.name) &&
          body.arguments?.diary_date !== env.NUTRITION_REPAIR_DATE)
      )
        return response({ error: 'Forbidden' }, 403);
      const protectedCodes = ['energy', 'protein', 'carbohydrate', 'fat', 'water', 'alcohol'];
      if (
        body.name === 'enrich_nutrition_entry' &&
        Array.isArray(body.arguments?.changes) &&
        body.arguments.changes.some((change) =>
          protectedCodes.some((code) => Object.hasOwn(change?.nutrients ?? {}, code))
        )
      )
        return response({ error: 'Protected historical nutrient' }, 403);
      return response(await call(env, body, now, true));
    },
    call,
    service,
    tools: (env) =>
      Object.entries(definitions)
        .filter(([n]) => allowed(env, n))
        .map(([name, [inputSchema, description]]) => ({
          name,
          inputSchema,
          description,
          annotations: {
            readOnlyHint: reads.has(name),
            destructiveHint: ['apply_nutrition_adjustment', 'rollback_nutrition_adjustment', 'revise_entry', 'remove_entry', 'rollback_nutrition_enrichment'].includes(name),
            idempotentHint: true,
            openWorldHint: false
          }
        }))
  };
})();
