-- Task 2. Today is not yet sold. Sales are fulfilled demand; unmet demand is separate.
alter table inventory.sales_history add column unmet_qty integer not null default 0 check (unmet_qty >= 0);

create function inventory.receive_on(p_day date) returns void
language plpgsql security invoker set search_path = '' as $$
begin
  update inventory.stock k set on_hand = k.on_hand + x.qty
  from (select l.sku, sum(l.qty)::int qty from inventory.po_lines l
        join inventory.purchase_orders o on o.id = l.po_id
        join inventory.demo_state st on st.run_id = o.run_id and st.id = 1
        where o.status = 'sent' and o.expected_arrival <= p_day group by l.sku) x
  where k.sku = x.sku;
  update inventory.purchase_orders o set status = 'received', received_on = p_day
  where o.run_id = (select run_id from inventory.demo_state where id = 1)
    and o.status = 'sent' and o.expected_arrival <= p_day;
end $$;

create or replace function public.inventory_receive_due(p_new_date date) returns jsonb
language plpgsql security invoker set search_path = '' as $$
declare st inventory.demo_state%rowtype; d date; r record; wanted int; sold int;
begin
  select * into st from inventory.demo_state where id = 1 for update;
  if p_new_date is null or p_new_date < st.as_of then raise exception 'Clock cannot move backward'; end if;
  d := st.as_of;
  while d < p_new_date loop
    perform inventory.receive_on(d);
    for r in select k.sku, k.on_hand, b.base from inventory.stock k join
      (values ('PAP-A4',20),('PEN-BLU',10),('NOTE-A5',6),('MARK-BLK',8),('TONER',3),('CHAIR',1),
              ('STAPLER',2),('FOLDER',15),('ENV',60),('TAPE',5),('CLIP',100),('LABEL',4)) b(sku,base)
      on b.sku = k.sku order by k.sku loop
      wanted := round(r.base * (array[1.1,1.0,1.0,1.1,1.2,0.6,1.0])[extract(isodow from d)::int]);
      sold := least(r.on_hand, wanted);
      insert into inventory.sales_history(sku,sale_date,qty,unmet_qty) values(r.sku,d,sold,wanted-sold);
      update inventory.stock set on_hand = on_hand - sold where sku = r.sku;
    end loop;
    d := d + 1;
  end loop;
  -- Arrivals on today's date are available, but today has not sold yet.
  perform inventory.receive_on(p_new_date);
  update inventory.demo_state set as_of = p_new_date where id = 1;
  return jsonb_build_object('as_of',p_new_date,'days_sold',p_new_date-st.as_of);
end $$;

-- Preserve the original reset policy; also remove generated history.
alter function public.inventory_reset_scenario(text) rename to inventory_reset_baseline;
alter function public.inventory_reset_baseline(text) set schema inventory;
create function public.inventory_reset_scenario(p_scenario text) returns jsonb
language plpgsql security invoker set search_path = '' as $$
declare result jsonb;
begin
  perform 1 from inventory.demo_state where id = 1 for update;
  result := inventory.inventory_reset_baseline(p_scenario);
  delete from inventory.sales_history where sale_date >= date '2026-03-01';
  return result;
end $$;
revoke all on function inventory.receive_on(date), inventory.inventory_reset_baseline(text), public.inventory_reset_scenario(text) from public,anon,authenticated;
grant execute on function inventory.receive_on(date), inventory.inventory_reset_baseline(text), public.inventory_reset_scenario(text) to service_role;
