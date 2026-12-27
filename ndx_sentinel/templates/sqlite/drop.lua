return function(ctx)
  -- Destructive. The plugin requires exact, single-use human approval.
  sn.db.exec("DROP TABLE [$store]")
  return {ok = true}
end
