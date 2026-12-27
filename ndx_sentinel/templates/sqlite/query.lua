return function(ctx)
  local p = ctx.input
  local allowed = {$allowed_fields}
  local operators = {eq = "=", ne = "!=", lt = "<", lte = "<=", gt = ">", gte = ">="}
  local function list(value)
    if type(value) == "string" then return sn.json.decode(value) end
    return value or {}
  end
  local projection = list(p.projection)
  for i, field in ipairs(projection) do
    assert(allowed[field], "Unknown projection")
    projection[i] = "[" .. field .. "]"
  end
  local selected = #projection > 0 and table.concat(projection, ", ") or "$columns"
  local sql = "SELECT " .. selected .. " FROM [$store]"
  local conditions, bindings = {}, {}
  for _, filter in ipairs(list(p.filters)) do
    assert(allowed[filter.column] and operators[filter.op], "Invalid filter")
    assert(filter.value ~= nil, "Null filters are not supported")
    table.insert(conditions, "[" .. filter.column .. "] " .. operators[filter.op] .. " ?")
    table.insert(bindings, filter.value)
  end
  if #conditions > 0 then sql = sql .. " WHERE " .. table.concat(conditions, " AND ") end
  if p.order_by and p.order_by ~= "" then
    assert(allowed[p.order_by], "Invalid order column")
    local descending = p.descending == true or p.descending == "true"
    sql = sql .. " ORDER BY [" .. p.order_by .. "]" .. (descending and " DESC" or " ASC")
  end
  local limit = math.min(math.max(tonumber(p.limit) or 50, 1), 100)
  table.insert(bindings, limit)
  local rows = sn.db.query(sql .. " LIMIT ?", unpack(bindings))
  return {rows = rows}
end
