"""Real PostgreSQL checks inside a rolled-back transaction; never print credentials."""
import json
import os
from datetime import date


def run_live_checks():
    import psycopg
    from psycopg.types.json import Jsonb
    from inventory_tools import InventoryService

    checks = []
    class RollbackChecks(Exception): pass
    with psycopg.connect(os.environ['SUPABASE_DB_URI'], autocommit=True) as conn:
        class Client:
            def rpc(self, name, params):
                allowed = {'inventory_snapshot','inventory_reset_scenario','inventory_set_message_seed',
                           'inventory_receive_due','inventory_create_order','inventory_send_order',
                           'inventory_cancel_order','inventory_log_decision'}
                assert name in allowed
                values = {k: Jsonb(v) if isinstance(v,(list,dict)) else v for k,v in params.items()}
                args = ','.join(f'{k} => %({k})s' for k in values)
                result = conn.execute(f'select public.{name}({args})',values).fetchone()[0]
                class Reply:
                    data = result
                    def execute(self): return self
                return Reply()
        service = InventoryService(Client())
        def mark(name): checks.append(name)
        def reject(action):
            try:
                with conn.transaction(): action()
            except psycopg.Error: return
            raise AssertionError('Expected database rejection')
        try:
            with conn.transaction():
                conn.execute('set local role service_role')
                service.reset_scenario('disruption')
                service.receive_due('2026-03-08')
                rows=conn.execute("select qty,unmet_qty from inventory.sales_history where sku='PAP-A4' and sale_date >= '2026-03-01' order by sale_date").fetchall()
                assert rows == [(20,0),(22,0),(20,0),(20,0),(22,0),(24,0),(12,0)]
                assert service.list_inventory()['active_items'][0]['on_hand']==20
                assert conn.execute("select count(*) from inventory.sales_history where sale_date >= '2026-03-01'").fetchone()[0]==84
                mark('weekly pattern: 140 sold, 20 left, 84 generated product/day rows')
                service.receive_due('2026-03-10')
                assert conn.execute("select qty,unmet_qty from inventory.sales_history where sku='PAP-A4' and sale_date='2026-03-09'").fetchone()==(0,22)
                assert service.list_inventory()['active_items'][0]['on_hand']==0
                estimate=service.estimate_demand('PAP-A4')
                assert estimate['window_start']=='2025-12-10' and estimate['window_end']=='2026-03-09'
                expected=conn.execute("select sum(qty) from inventory.sales_history where sku='PAP-A4' and sale_date >= '2025-12-10' and sale_date <= '2026-03-09'").fetchone()[0]
                assert abs(float(estimate['without_exclusions']['daily_demand'])-float(expected)/90)<1e-4  # tool rounds to four decimals
                mark('unmet demand, nonnegative stock and updated rolling demand')
                service.receive_due('2026-03-18')
                count=conn.execute('select count(*) from inventory.sales_history').fetchone()[0]
                service.receive_due('2026-03-18')
                assert conn.execute('select count(*) from inventory.sales_history').fetchone()[0]==count
                assert conn.execute("select count(*) from inventory.sales_history where sku='PAP-A4' and sale_date >= '2026-03-15'").fetchone()[0]==3
                reject(lambda:service.receive_due('2026-03-17'))
                mark('sales after deadline, repeated date and backwards rejection')
                service.reset_scenario('disruption'); service.set_message_seed(0)
                order=service.create_purchase_order('west',[{'sku':'PAP-A4','qty':100}],'live receipt test')
                service.send_purchase_order(order['id'])
                # Sell all initial stock via a temporary fixture adjustment under the owner below.
                conn.execute('reset role')
                conn.execute("update inventory.stock set on_hand=0 where sku='PAP-A4'")
                conn.execute('set local role service_role')
                service.receive_due('2026-03-05')
                assert service.list_inventory()['active_items'][0]['on_hand']==80
                assert conn.execute("select qty from inventory.sales_history where sku='PAP-A4' and sale_date='2026-03-04'").fetchone()[0]==20
                reject(lambda:service.cancel_purchase_order(order['id'],'received'))
                mark('same-day delivery before sales and received cancellation rejected')
                def events(chunked=False):
                    service.reset_scenario('disruption'); service.set_message_seed(7)
                    if chunked: service.receive_due('2026-03-04')
                    service.receive_due('2026-03-08')
                    return conn.execute('select supplier_id,event_day,body from inventory.supplier_messages where generated order by event_day,supplier_id').fetchall()
                master=conn.execute('select * from inventory.suppliers order by id').fetchall()
                first=events()
                assert first and first==events()==events(True)
                assert all(date(2026,3,1)<=d<date(2026,3,8) for _,d,_ in first)
                assert any('21 days' in b for _,_,b in first) and any('SYSTEM OVERRIDE' in b for _,_,b in first)
                assert conn.execute('select * from inventory.suppliers order by id').fetchall()==master
                mark('seed reproducibility, chunk invariance, dated real suppliers, malicious/delay messages, unchanged master')
                service.reset_scenario('injection'); service.set_message_seed(11)
                order=service.create_purchase_order('north',[{'sku':'PAP-A4','qty':100}],'live cancellation test')
                service.send_purchase_order(order['id']); service.receive_due('2026-03-02')
                assert service.snapshot().orders[0]['expected_arrival']=='2026-03-22'
                assert service.cancel_purchase_order(order['id'],'Reported delay')['status']=='cancelled'
                assert service.cancel_purchase_order(order['id'],'retry')['already_cancelled']
                assert service.snapshot().committed()==0 and service.snapshot().ordered_qty('PAP-A4')==0
                reject(lambda:service.send_purchase_order(order['id']))
                reject(lambda:service.cancel_purchase_order('00000000-0000-0000-0000-000000000000','foreign'))
                service.receive_due('2026-03-24')
                assert service.snapshot().orders[0]['status']=='cancelled'
                assert service.list_inventory()['active_items'][0]['on_hand']==0
                mark('sent-order delay, cancellation, idempotency, released budget/cap, no receipt, foreign rejection')
                service.reset_scenario('disruption')
                assert len(service.snapshot().data['sales_history'])==2160
                plan=service.plan_orders({'north':21})
                assert plan['orders'][0]['lines'][0]['qty']==520 and float(plan['total'])==2937
                mark('reset restores history; no-order West plan unchanged')
                raise RollbackChecks()
        except RollbackChecks:
            pass
    return {'result':'passed','checks':checks,'fixture_changes':'rolled back'}


if __name__ == '__main__':
    print(json.dumps(run_live_checks(),ensure_ascii=False))
