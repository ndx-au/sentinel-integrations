return function(ctx)
  local row = sn.db.one("SELECT COUNT(*) AS count FROM [$store]")
  sn.log.info("Summary generated")
  return {count = row.count}
end
