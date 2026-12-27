return function(ctx)
  local p = ctx.input
  sn.db.transaction(function()
    sn.db.exec($schema)
    sn.db.exec($insert, $values)
  end)
  return {ok = true}
end
