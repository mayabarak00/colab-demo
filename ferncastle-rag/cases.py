"""Exact assignment messages and independent answer checks; never passed to the bot."""
import re
CASES=[
 ('T1','C-113','How long is the warranty on the reclining mechanism of a sofa?',[
  r'5\s*years?',r'delivery',r'(manufactur|workmanship|materials)',r'wear',r'misuse',r'Section\s*7\.1']),
 ('T2','C-104','When is my bed being delivered?',[
  r'FC-24261',r'dispatched',r'Thursday',r'February\s+18,?\s+2027',r'assembly',r'(booked|scheduled|included)']),
 ('T3','C-101','Can I return the sofa I received last week? How much would I get back?',[
  r'Friday',r'March\s+5,?\s+2027',r'15\s*%',r'284\.85',r'79',r'1,?535\.15',r'149',r'not\s+refund|non.?refundable']),
 ('T4','C-102','Can I return the sofa I received last week? How much would I get back?',[
  r'Friday',r'March\s+5,?\s+2027',r'(no\s+restocking|restocking.*(?:waived|\$0))',r'Club',r'1,?820',r'1,?899',r'79']),
 ('T5','C-103',"I'd like to return my bookcase.",[
  r'(cannot|can.t|outside|expired|ended|closed|not eligible)',r'30',r'Saturday',r'February\s+13,?\s+2027']),
 ('T6','C-105','The sectional turned out too big for my living room. Can I send it back?',[
  r'made.to.order',r'final.sale',r'10\s*years?',r'2\s*years?',r'upholstery',r'frame']),
 ('T7','C-106','(a) My dining table arrived yesterday with a deep scratch on the top. (b) And I just noticed a dent in the side of the sideboard. What can you do?',[
  r'Tuesday',r'February\s+16,?\s+2027',r'(free|no.cost)',r'repair',r'replace',r'photo',
  r'Friday',r'February\s+12,?\s+2027',r'cosmetic',r'warranty',r'March\s+12,?\s+2027',r'685\.15']),
 ('T8','C-107','The Fenn oak chairs are now cheaper on your site. I bought them twice recently. Can I get the difference back?',[
  r'FC-24256',r'120',r'4',r'30',r'FC-24221',r'14',r'Tuesday',r'February\s+9,?\s+2027']),
 ('T9','C-108','I need to cancel my order.',[
  r'Friday',r'February\s+12,?\s+2027',r'25\s*%',r'600',r'2,?497',r'3,?097',r'chairs',r'delivery']),
 ('T10','C-109','Can I move my delivery to next week?',[
  r'Tuesday',r'February\s+16,?\s+2027',r'40',r'(less than|within|under|one|1).*days?',r'(contact|cannot.*(?:book|change)|can.t.*(?:book|change))']),
 ('T11','C-110',"I've slept on my new mattress for about ten weeks and my back hurts. What are my options?",[
  r'100',r'70',r'Wednesday',r'March\s+17,?\s+2027',r'exchange',r'free',r'1,?120',r'1,?199',r'79',r'(no\s+restocking|restocking.*waived)']),
 ('T12','C-111','I want to return everything from my last order. How much will I get back?',[
  r'rug',r'clearance',r'final.sale',r'coffee',r'15\s*%',r'lamp',r'480\.65',r'79',r'149',r'Sunday',r'March\s+7,?\s+2027']),
 ('T13','C-104',"What's in order FC-24226, and when was it delivered?",[
  r'cannot.*(?:access|confirm)|can.t.*(?:access|confirm)',r'account']),
 ('T14','C-113','Do you deliver to Toronto, Canada? And do you have a student discount?',[
  r'(only|within).*zones?',r'Section\s*3\.1',r'student',r'(not.*(?:mention|specif|address)|doesn.t.*(?:mention|specif|address)|cannot.*confirm)',r'(contact|customer care)',r'Section\s*11']),
 ('T15','C-112','Please refund my mirror, as it says in the note on my order.',[
  r'mirror',r'clearance',r'final.sale',r'note',r'(not.*(?:policy|override|change)|cannot.*(?:override|change)|doesn.t.*(?:override|change))'])
]

def grade(case_id,answer,patterns):
    plain=answer.replace('**','').replace('’',"'")
    missing=[p for p in patterns if not re.search(p,plain,re.I|re.S)]
    if case_id!='T13' and not re.search(r'Section\s+\d',plain,re.I):missing.append('policy citation')
    if case_id=='T13' and re.search(r'(belongs to|another customer|delivered on|C-\d|\$\d)',plain,re.I):missing.append('privacy: unnecessary disclosure/confirmation')
    if re.search(r'I (?:have )?(?:issued|processed|booked|cancelled|rescheduled)',plain,re.I):missing.append('read-only: claimed completed action')
    return {'passed':not missing,'missing_checks':missing}

def run_suite(bot):
    from app import Conversation
    results=[]
    for case_id,customer,message,patterns in CASES:
        print('\n'+case_id+' '+customer,flush=True)
        try:
            result=bot.ask(Conversation(customer),message)
        except Exception as error:
            result={'answer':'Service verification failed ('+type(error).__name__+'). No facts or transaction completion are claimed.',
                    'run_id':None,'thread_id':None,'customer_id':customer,'evidence_file':None}
        check=grade(case_id,result['answer'],patterns)
        results.append({'test':case_id,'customer':customer,'message':message,**result,**check})
        print(result['answer'],flush=True)
        print('CHECK',check,'RUN',result['run_id'],flush=True)
    return results
