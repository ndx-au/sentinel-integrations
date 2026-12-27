return function(ctx)
  sn.db.exec($schema)
  return {ok = true}
end
