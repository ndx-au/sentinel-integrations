return function(ctx)
  local p = ctx.input
  local duplicate = sn.db.transaction(function()
    sn.db.exec($schema)
    sn.db.exec("CREATE TABLE IF NOT EXISTS _agent_operations (id TEXT PRIMARY KEY, args_digest TEXT NOT NULL)")
    if p._operation_id then
      local old = sn.db.one("SELECT args_digest FROM _agent_operations WHERE id = ?", p._operation_id)
      if old then
        assert(old.args_digest == p._args_digest, "Operation conflict")
        return true
      end
    end
    sn.db.exec($insert, $values)
    if p._operation_id then
      assert(p._args_digest, "Missing operation digest")
      sn.db.exec("INSERT INTO _agent_operations (id, args_digest) VALUES (?, ?)",
                 p._operation_id, p._args_digest)
    end
    return false
  end)
  if not duplicate then sn.log.info("Record inserted") end
  return {ok = true, duplicate = duplicate}
end
