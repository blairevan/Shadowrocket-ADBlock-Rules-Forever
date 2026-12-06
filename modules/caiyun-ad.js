/** Suppress Caiyun Weather /v1/activity promotions without logging raw URLs or touching VIP rights. */
(function () {
  var url = $request.url || "";
  if (!/^https:\/\/(?:wrapper|biz)\.cyapi\.cn\/v1\/activity(?:\?|$)/.test(url)) {
    $done({});
    return;
  }
  var raw = $response.body;
  if (!raw || typeof raw !== "string") {
    $done({});
    return;
  }
  var body;
  try {
    body = JSON.parse(raw);
  } catch (err) {
    $done({});
    return;
  }
  if (!body || typeof body !== "object") {
    $done({});
    return;
  }

  var removed = 0;
  if (url.indexOf("type_id=A03") >= 0) {
    if (typeof body.interval === "number" && body.interval < 2592000) {
      body.interval = 2592000;
    }
    if (Array.isArray(body.activities)) {
      for (var i = 0; i < body.activities.length; i++) {
        var act = body.activities[i];
        if (act && act.feature === true && act.name && act.type) {
          act.feature = false;
          removed++;
        }
      }
    }
  } else if (Array.isArray(body.activities) && body.activities.length > 0) {
    removed += body.activities.length;
    body.activities = [{ items: [] }];
  }

  if (removed > 0) {
    $done({ body: JSON.stringify(body) });
  } else {
    $done({});
  }
}());
