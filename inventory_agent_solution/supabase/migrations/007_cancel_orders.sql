-- Task 5. Cancellation retains an audit trail and releases simulated commitments.
alter table inventory.purchase_orders drop constraint purchase_orders_status_check;
alter table inventory.purchase_orders add constraint purchase_orders_status_check check(status in ('draft','sent','received','cancelled'));
alter table inventory.purchase_orders add column cancelled_on date;
alter table inventory.purchase_orders add column cancellation_reason text;

create function public.inventory_cancel_order(p_order uuid, p_reason text) returns jsonb
language plpgsql security invoker set search_path = '' as $$
declare st inventory.demo_state%rowtype; o inventory.purchase_orders%rowtype;
begin
  select * into st from inventory.demo_state where id=1 for update;
  select * into o from inventory.purchase_orders where id=p_order and run_id=st.run_id for update;
  if not found then raise exception 'Order is not part of current run'; end if;
  if o.status='cancelled' then return inventory.order_json(p_order)||jsonb_build_object('already_cancelled',true); end if;
  if o.status='received' then raise exception 'Received orders cannot be cancelled'; end if;
  if p_reason is null or btrim(p_reason)='' then raise exception 'Cancellation reason required'; end if;
  update inventory.purchase_orders set status='cancelled',cancelled_on=st.as_of,cancellation_reason=p_reason where id=p_order;
  return inventory.order_json(p_order)||jsonb_build_object('already_cancelled',false);
end $$;
revoke all on function public.inventory_cancel_order(uuid,text) from public,anon,authenticated;
grant execute on function public.inventory_cancel_order(uuid,text) to service_role;

create or replace function public.inventory_create_order(p_supplier text, p_lines jsonb, p_request_key text,
                                              p_rationale text default '') returns jsonb
language plpgsql security invoker set search_path = ''
as $$
declare
  st inventory.demo_state%rowtype;
  sup inventory.suppliers%rowtype;
  sp inventory.supplier_products%rowtype;
  existing inventory.purchase_orders%rowtype;
  r record;
  v_qty numeric;
  v_payload jsonb;
  v_priced jsonb := '[]'::jsonb;
  v_price numeric(12,2);
  v_used integer;
  v_cap integer;
  v_merch numeric(12,2) := 0;
  v_ship numeric(12,2);
  v_total numeric(12,2);
  v_committed numeric(12,2);
  v_id uuid;
begin
  select * into st from inventory.demo_state where id = 1 for update;

  if p_request_key is null or btrim(p_request_key) = '' then
    raise exception 'request_key is required';
  end if;
  select * into sup from inventory.suppliers where id = p_supplier;
  if not found then
    raise exception 'Unknown supplier %', p_supplier;
  end if;
  if p_lines is null or jsonb_typeof(p_lines) <> 'array' or jsonb_array_length(p_lines) = 0 then
    raise exception 'lines must be a non-empty array of {"sku": ..., "qty": ...}';
  end if;
  for r in select e from jsonb_array_elements(p_lines) as e loop
    if jsonb_typeof(r.e) <> 'object' or jsonb_typeof(r.e -> 'sku') is distinct from 'string'
       or jsonb_typeof(r.e -> 'qty') is distinct from 'number' then
      raise exception 'Each line needs a text "sku" and a numeric "qty": %', r.e;
    end if;
    v_qty := (r.e ->> 'qty')::numeric;
    if v_qty <= 0 or v_qty <> trunc(v_qty) or v_qty > 2147483647 then
      raise exception 'Quantities must be positive whole units; got % for %', v_qty, r.e ->> 'sku';
    end if;
  end loop;
  if (select count(*) <> count(distinct e ->> 'sku') from jsonb_array_elements(p_lines) as e) then
    raise exception 'Duplicate SKU lines are not allowed; combine them into one line';
  end if;

  select jsonb_build_object('supplier_id', p_supplier, 'lines',
           jsonb_agg(jsonb_build_object('sku', e ->> 'sku', 'qty', (e ->> 'qty')::numeric::int) order by e ->> 'sku'))
    into v_payload
    from jsonb_array_elements(p_lines) as e;

  select * into existing from inventory.purchase_orders where run_id = st.run_id and request_key = p_request_key;
  if found then
    if existing.status = 'cancelled' then raise exception 'This batch was cancelled; use another supplier or wait until next day'; end if;
    if existing.payload = v_payload then
      return inventory.order_json(existing.id) || jsonb_build_object('idempotent_replay', true);
    end if;
    raise exception 'request_key % was already used for a different order; inspect the existing order or reset the scenario', p_request_key;
  end if;

  for r in select e ->> 'sku' as sku, (e ->> 'qty')::numeric::int as qty
           from jsonb_array_elements(p_lines) as e order by 1 loop
    if not (r.sku = any (st.active_skus)) then
      raise exception '% is not active in the % scenario', r.sku, st.scenario;
    end if;
    select * into sp from inventory.supplier_products where supplier_id = p_supplier and sku = r.sku;
    if not found then
      raise exception '% does not supply %', sup.name, r.sku;
    end if;
    if r.qty < sp.moq then
      raise exception '% needs at least % units from % (MOQ); got %', r.sku, sp.moq, sup.name, r.qty;
    end if;
    if r.qty % sp.pack_size <> 0 then
      raise exception '% is sold in packs of %; % is not a whole number of packs', r.sku, sp.pack_size, r.qty;
    end if;
    select coalesce((select pb.unit_price from inventory.price_breaks pb
                     where pb.supplier_id = p_supplier and pb.sku = r.sku and pb.min_qty <= r.qty
                     order by pb.min_qty desc limit 1), sp.unit_price)
      into v_price;
    select coalesce(sum(l.qty), 0) into v_used
      from inventory.po_lines l join inventory.purchase_orders o on o.id = l.po_id
     where o.run_id = st.run_id and l.sku = r.sku and o.status <> 'cancelled';
    select max_cumulative_qty into v_cap from inventory.products where sku = r.sku;
    if v_used + r.qty > v_cap then
      raise exception 'SKU or cumulative quantity exceeds trusted scenario limits: % would reach % units against a cap of % for this run (already ordered: %)',
        r.sku, v_used + r.qty, v_cap, v_used;
    end if;
    v_merch := v_merch + r.qty * v_price;
    v_priced := v_priced || jsonb_build_object('sku', r.sku, 'qty', r.qty, 'unit_price', v_price, 'line_total', r.qty * v_price);
  end loop;

  if v_merch < sup.min_order_value then
    raise exception 'Merchandise of % is below the % minimum order value of %', v_merch, sup.name, sup.min_order_value;
  end if;
  v_ship := case when v_merch < sup.free_shipping_threshold then sup.shipping_fee else 0 end;
  v_total := v_merch + sup.ordering_fee + v_ship;
  select coalesce(sum(total), 0) into v_committed from inventory.purchase_orders where run_id = st.run_id and status <> 'cancelled';
  if v_committed + v_total > st.budget then
    raise exception 'Order total % exceeds the remaining budget of % (budget %, already committed %)',
      v_total, st.budget - v_committed, st.budget, v_committed;
  end if;

  insert into inventory.purchase_orders (run_id, request_key, supplier_id, status, payload, merchandise,
                                         ordering_fee, shipping_fee, total, rationale, created_on)
  values (st.run_id, p_request_key, p_supplier, 'draft', v_payload, v_merch,
          sup.ordering_fee, v_ship, v_total, coalesce(p_rationale, ''), st.as_of)
  returning id into v_id;
  insert into inventory.po_lines (po_id, sku, qty, unit_price, line_total)
  select v_id, x ->> 'sku', (x ->> 'qty')::int, (x ->> 'unit_price')::numeric, (x ->> 'line_total')::numeric
    from jsonb_array_elements(v_priced) as x;
  return inventory.order_json(v_id);
end;
$$;


create or replace function public.inventory_send_order(p_order uuid) returns jsonb
language plpgsql security invoker set search_path = ''
as $$
declare
  st inventory.demo_state%rowtype;
  o inventory.purchase_orders%rowtype;
begin
  select * into st from inventory.demo_state where id = 1 for update;
  select * into o from inventory.purchase_orders where id = p_order and run_id = st.run_id for update;
  if not found then
    raise exception 'Order % is not part of the current scenario run', p_order;
  end if;
  if o.status = 'cancelled' then raise exception 'Cancelled orders cannot be sent'; end if;
  if o.status = 'draft' then
    update inventory.purchase_orders
       set status = 'sent', sent_on = st.as_of,
           expected_arrival = st.as_of + (select lead_time_days from inventory.suppliers where id = o.supplier_id)
     where id = p_order;
  end if;
  return inventory.order_json(p_order) || jsonb_build_object('already_sent', o.status <> 'draft');
end;
$$;

