-- Proposal only. Never run automatically against app.py/.env/production.
-- PostgreSQL; outputs aggregates only. NULL counts mean a cell has <5 users.
-- Timestamps written by datetime.utcnow() are interpreted as UTC.
-- Release boundary: 2026-04-18 00:00 JST = 2026-04-17 15:00 UTC.
BEGIN READ ONLY;
SET LOCAL statement_timeout = '10s';
SET LOCAL lock_timeout = '1s';

-- Current surviving accounts, NOT lifetime registrations or a release-period cohort.
WITH stock AS (
  SELECT u.id, NULLIF(BTRIM(u.username), '') IS NOT NULL AS setup_complete,
         COALESCE(SUM(up.quantity), 0) AS quantity
  FROM users u LEFT JOIN user_photos up ON up.user_id = u.id GROUP BY u.id
), metrics AS (
  SELECT 'current_accounts' AS metric, COUNT(*) AS n FROM stock
  UNION ALL SELECT 'current_setup_complete', COUNT(*) FROM stock WHERE setup_complete
  UNION ALL SELECT 'current_accounts_with_photos', COUNT(*) FROM stock WHERE quantity > 0
  UNION ALL SELECT 'current_accounts_without_photos', COUNT(*) FROM stock WHERE quantity = 0
)
SELECT metric, CASE WHEN n >= 5 THEN n END AS count_minimum_5 FROM metrics ORDER BY metric;

WITH stock AS (
  SELECT u.id, COALESCE(SUM(up.quantity), 0) AS quantity
  FROM users u LEFT JOIN user_photos up ON up.user_id = u.id GROUP BY u.id
)
SELECT CASE WHEN COUNT(*) >= 5 THEN AVG(quantity) END AS current_mean_photos,
       CASE WHEN COUNT(*) >= 5 THEN PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY quantity) END AS current_median_photos
FROM stock;

WITH stock AS (
  SELECT u.id, COALESCE(SUM(up.quantity), 0) AS quantity
  FROM users u LEFT JOIN user_photos up ON up.user_id = u.id GROUP BY u.id
), bins AS (
  SELECT CASE WHEN quantity = 0 THEN '0' WHEN quantity < 10 THEN '1-9'
              WHEN quantity < 100 THEN '10-99' WHEN quantity < 1000 THEN '100-999'
              ELSE '1000+' END AS photo_count_band FROM stock
)
SELECT photo_count_band, CASE WHEN COUNT(*) >= 5 THEN COUNT(*) END AS users_minimum_5
FROM bins GROUP BY photo_count_band ORDER BY photo_count_band;

-- Group usage means positive owned stock, not selected_groups (all groups are free).
WITH group_users AS (
  SELECT DISTINCT up.user_id, m.group_id FROM user_photos up
  JOIN photos p ON p.id = up.photo_id JOIN members m ON m.id = p.member_id
  WHERE up.quantity > 0
)
SELECT g.key AS group_key, CASE WHEN COUNT(gu.user_id) >= 5 THEN COUNT(gu.user_id) END AS current_owners_minimum_5
FROM groups g LEFT JOIN group_users gu ON gu.group_id = g.id GROUP BY g.key ORDER BY g.key;

WITH wish_users AS (
  SELECT user_id FROM want_photos UNION SELECT user_id FROM want_members
), listing_users AS (
  SELECT DISTINCT user_id FROM trade_listings WHERE created_at >= TIMESTAMP '2026-04-17 15:00:00'
)
SELECT 'current_wishlist_users_all_dates' AS metric,
       CASE WHEN COUNT(*) >= 5 THEN COUNT(*) END AS users_minimum_5 FROM wish_users
UNION ALL
SELECT 'surviving_listing_users_created_since_release',
       CASE WHEN COUNT(*) >= 5 THEN COUNT(*) END FROM listing_users;

-- Counts refer to surviving records. Account deletion may have cascaded historical rows.
SELECT status, COUNT(*) AS surviving_listings_created_since_release
FROM trade_listings WHERE created_at >= TIMESTAMP '2026-04-17 15:00:00' GROUP BY status ORDER BY status;

-- accepted = currently agreed; completed = both received. Not lifetime accepted transitions.
SELECT status, COUNT(*) AS surviving_proposals_created_since_release
FROM trade_proposals WHERE created_at >= TIMESTAMP '2026-04-17 15:00:00' GROUP BY status ORDER BY status;

-- An observed-write proxy, NEVER a true last-login/last-activity timestamp.
-- No row per user or user identifier leaves this query.
WITH observations AS (
  SELECT user_id, created_at AS observed_at FROM want_photos
  UNION ALL SELECT user_id, created_at FROM trade_listings
  UNION ALL SELECT sender_id, created_at FROM trade_messages WHERE sender_id IS NOT NULL
), recent AS (
  SELECT u.id, MAX(o.observed_at) AS observed_at FROM users u LEFT JOIN observations o
    ON o.user_id = u.id AND o.observed_at >= TIMESTAMP '2026-04-17 15:00:00' GROUP BY u.id
), bins AS (
  SELECT CASE WHEN observed_at IS NULL THEN 'unknown'
    WHEN observed_at >= (CURRENT_TIMESTAMP AT TIME ZONE 'UTC') - INTERVAL '7 days' THEN 'observed_write_within_7_days'
    WHEN observed_at >= (CURRENT_TIMESTAMP AT TIME ZONE 'UTC') - INTERVAL '30 days' THEN 'observed_write_within_30_days'
    ELSE 'observed_write_older' END AS activity_proxy FROM recent
)
SELECT activity_proxy, CASE WHEN COUNT(*) >= 5 THEN COUNT(*) END AS users_minimum_5
FROM bins GROUP BY activity_proxy ORDER BY activity_proxy;
ROLLBACK;
