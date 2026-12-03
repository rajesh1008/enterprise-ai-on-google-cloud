import unittest,copy
from dataclasses import asdict,replace
from gcplab_ext.enterprise_c240.lab import *
class TestEnterprise(unittest.TestCase):
    def setUp(self):self.k,self.a,self.b,self.f=fixture();self.ap=Approvals(Ed25519PrivateKey.from_private_bytes(bytes([3])*32));self.w=Workspace(self.k,self.ap)
    def tearDown(self):self.k.db.close()
    def ids(self,u):return [x.source for x in self.k.query(u,'refund')]
    def test_alice(self):self.assertEqual(self.ids(self.a),['private','public'])
    def test_bob(self):self.assertEqual(self.ids(self.b),['public'])
    def test_foreign(self):self.assertEqual(self.ids(self.f),['foreign'])
    def test_unknown(self):self.assertEqual(self.ids(User('bank','unknown')),[])
    def test_membership_revocation(self):
        c=self.k.query(self.a,'refund');self.k.db.execute('DELETE FROM member');self.assertEqual(self.ids(self.a),['public']);self.assertRaises(Denied,self.k.deliver,c,[self.a])
    def test_shared_audience(self):self.assertRaises(Denied,self.k.deliver,self.k.query(self.a,'refund'),[self.a,self.b])
    def test_citation_tamper(self):self.assertRaises(Denied,self.k.deliver,[replace(self.k.query(self.b,'refund')[0],excerpt='wrong')],[self.b])
    def test_revision_change(self):
        self.k.put('public','bank',2,1,'refund changed',['u:alice','u:bob']);self.assertEqual(self.ids(self.b),[]);self.k.sync();self.assertEqual(self.ids(self.b),['public'])
    def test_withdrawn(self):self.k.put('public','bank',1,2,'refund policy 35 pounds',['u:alice','u:bob'],1);self.assertEqual(self.ids(self.b),[])
    def test_equal_revision_change(self):self.assertRaises(Denied,self.k.put,'public','bank',1,1,'changed',['u:bob'])
    def test_tenant_change(self):self.assertRaises(Denied,self.k.put,'public','foreign',2,2,'changed',['u:bob'])
    def test_query_syntax(self):self.assertRaises(Denied,self.k.query,self.a,'refund OR *')
    def request(self,op='send'):
        c=self.k.query(self.b,'refund');r={'id':'x','op':op,'body':self.k.deliver(c,[self.b]),'audience':[asdict(self.b)],'target':'draft','revision':1};return r,c
    def test_send(self):r,c=self.request();self.assertEqual(self.w.apply(r,c,[self.b],self.ap.sign(r,9,1)),'committed locally')
    def test_no_approval(self):r,c=self.request();self.assertRaises(Denied,self.w.apply,r,c,[self.b],None)
    def test_expired(self):r,c=self.request();self.assertRaises(Denied,self.w.apply,r,c,[self.b],self.ap.sign(r,1,1))
    def test_policy_rev(self):r,c=self.request();self.w.rev=2;self.assertRaises(Denied,self.w.apply,r,c,[self.b],self.ap.sign(r,9,1))
    def test_changed_request(self):r,c=self.request();s=self.ap.sign(r,9,1);r['target']='different';self.assertRaises(Denied,self.w.apply,r,c,[self.b],s)
    def test_replay(self):r,c=self.request();s=self.ap.sign(r,9,1);self.w.apply(r,c,[self.b],s);self.assertEqual(self.w.apply(r,c,[self.b],s),'replay');self.assertEqual(len(self.w.effects),1)
    def test_conflicting_replay(self):r,c=self.request();self.w.apply(r,c,[self.b],self.ap.sign(r,9,1));r['target']='changed';self.assertRaises(Denied,self.w.apply,r,c,[self.b],self.ap.sign(r,9,1))
    def test_edit_revision(self):r,c=self.request('edit');self.w.docs['draft']=2;self.assertRaises(Denied,self.w.apply,r,c,[self.b],None)
    def test_draft(self):r,c=self.request('draft');self.assertEqual(self.w.apply(r,c,[self.b],None),'committed locally')
    def test_plan_good(self):self.assertEqual(review_plan(good_plan()),digest(good_plan()))
    def test_plan_unknown(self):p=good_plan();p['resource_changes'][0]['unknown']=True;self.assertRaises(Denied,review_plan,p)
    def test_plan_destroy(self):p=good_plan();p['resource_changes'][0]['actions']=['delete','create'];self.assertRaises(Denied,review_plan,p)
    def test_plan_public(self):p=good_plan();p['resource_changes'][0]['after']['public_access_prevention']='inherited';self.assertRaises(Denied,review_plan,p)
    def test_plan_region(self):p=good_plan();p['resource_changes'][0]['after']['location']='US';self.assertRaises(Denied,review_plan,p)
    def test_plan_incomplete(self):p=good_plan();p['complete']=False;self.assertRaises(Denied,review_plan,p)
    def test_repo_fixed(self):r=run_repo(FIX);self.assertEqual(r['decision'],'MERGED_LOCAL');self.assertEqual(r['main'],r['head'])
    def test_repo_baseline(self):r=run_repo(BASE);self.assertEqual(r['test_status'],'FAIL');self.assertEqual(r['main'],r['base'])
    def test_repo_bad(self):r=run_repo(BAD);self.assertEqual(r['decision'],'HOLD');self.assertEqual(r['test_status'],'FAIL')
    def test_repo_unapproved(self):r=run_repo(FIX,False);self.assertEqual(r['test_status'],'PASS');self.assertEqual(r['main'],r['base'])
    def test_repo_protected(self):self.assertRaises(Denied,run_repo,FIX,True,'test_fee.py')
    def test_repo_unknown(self):self.assertRaises(Denied,run_repo,'not fixture code')
    def test_foreign_target(self):r,c=self.request('draft');r['target']='other';self.assertRaises(Denied,self.w.apply,r,c,[self.b],None)
    def test_foreign_audience(self):
        c=self.k.query(self.f,'refund');r={'id':'f','op':'draft','body':self.k.deliver(c,[self.f]),'audience':[asdict(self.f)],'target':'draft','revision':1};self.assertRaises(Denied,self.w.apply,r,c,[self.f],None)
    def test_bound_id(self):r,c=self.request();s=self.ap.sign(r,9,1);r['id']='other';self.assertRaises(Denied,self.w.apply,r,c,[self.b],s)
    def test_bad_signature(self):r,c=self.request();record,sig=self.ap.sign(r,9,1);self.assertRaises(Denied,self.w.apply,r,c,[self.b],(record,'00'*64))
    def test_stale_delivery_after_approval(self):
        r,c=self.request();s=self.ap.sign(r,9,1);self.k.put('public','bank',1,2,'refund policy 35 pounds',['u:alice']);self.assertRaises(Denied,self.w.apply,r,c,[self.b],s)
