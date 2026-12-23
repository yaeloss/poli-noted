import os, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
import refresh, publish

class Checks(unittest.TestCase):
    def test_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for i in range(2):
                stem='notes-%05d'%i
                with zipfile.ZipFile(root/(stem+'.zip'),'w') as z:
                    z.writestr(stem+'.tsv','text\\tid\\nhello\\t42\\n'.replace('\\t','\t').replace('\\n','\n'))
            self.assertEqual(list(refresh.records(root,'notes',['id'])),[(b'42',)]*2)

    def test_status_changes(self):
        data={'members':[dict(b='B',st='NJ',c='S',p='I',ac=['handle'])],'posts':[]}
        notes={'2000000000000000000':[(1,'2','2026-01-01','text'),(1,'3','2026-01-02','more')]}
        known={k:'handle' for k in notes}
        refresh.assemble(data,notes,known)
        self.assertEqual((data['members'][0]['np'],data['members'][0]['cn']),(1,2))
        notes[next(iter(notes))].pop()
        refresh.assemble(data,notes,known)
        self.assertEqual(data['members'][0]['cn'],1)

    def work(self,targets):
        return dict(data=dict(members=[],posts=[],meta={'dataDate':'2026-12-22'}),notes={},
                    targets=targets,state=dict(matched={}))

    def ids(self,start,count):
        return [str(i) for i in range(start,start+count)]

    def lookup_ids(self,lookup):
        return [call.args[1]['ids'].split(',') for call in lookup.call_args_list]

    @patch('publish.save')
    @patch('publish.push')
    @patch('publish.lookup',return_value=[])
    def test_cap(self,lookup,*_):
        self.assertEqual(refresh.DAILY_POST_LOOKUPS,500)
        work=self.work(['1'])
        budget={}
        publish.publish(work,{},budget)
        publish.publish(work,{},budget)
        self.assertEqual(lookup.call_count,1)
        work['targets']=self.ids(1,501)
        with self.assertRaises(ValueError):
            publish.publish(work,{},budget)

    @patch('publish.save')
    @patch('publish.push')
    @patch('publish.lookup',return_value=[])
    def test_batches_of_100(self,lookup,*_):
        budget={}
        publish.publish(self.work(self.ids(1,250)),{},budget)
        batches=self.lookup_ids(lookup)
        self.assertEqual([len(batch) for batch in batches],[100,100,50])
        self.assertEqual(sum(batches,[]),self.ids(1,250))
        self.assertEqual(budget['posts'],self.ids(1,250))

    @patch('publish.save')
    @patch('publish.push')
    @patch('publish.lookup',return_value=[])
    def test_daily_budget_across_runs(self,lookup,*_):
        budget={}
        publish.publish(self.work(self.ids(1,200)),{},budget)
        self.assertEqual(lookup.call_count,2)
        self.assertEqual(len(budget['posts']),200)
        publish.publish(self.work(self.ids(201,400)),{},budget)
        self.assertEqual(sum(len(batch) for batch in self.lookup_ids(lookup)),500)
        self.assertEqual(len(budget['posts']),500)
        self.assertEqual(budget['posts'][:200],self.ids(1,200))
        self.assertEqual(budget['posts'][200:],self.ids(201,300))
        lookup.reset_mock()
        publish.publish(self.work(self.ids(501,50)),{},budget)
        lookup.assert_not_called()
        self.assertEqual(len(budget['posts']),500)

    @patch('publish.save')
    @patch('publish.push')
    @patch('publish.lookup',return_value=[])
    def test_full_daily_cap(self,lookup,*_):
        budget={}
        publish.publish(self.work(self.ids(1,500)),{},budget)
        self.assertEqual([len(batch) for batch in self.lookup_ids(lookup)],[100]*5)
        self.assertEqual(len(budget['posts']),500)
        lookup.reset_mock()
        publish.publish(self.work(self.ids(501,100)),{},budget)
        lookup.assert_not_called()

    @patch('publish.save')
    @patch('publish.push')
    @patch('publish.lookup')
    def test_mid_batch_error_pauses_and_keeps_matches(self,lookup,*_):
        lookup.side_effect=[[{'id':'1','author_id':'9'}],LookupError('unavailable')]
        work=self.work(self.ids(1,150))
        work['data']['members']=[dict(b='B',st='NJ',c='S',p='I',ac=['handle'])]
        work['notes']={'1':[(1,'2','2026-12-22','text')]}
        budget={}
        publish.publish(work,{'handle':'9'},budget)
        self.assertTrue(budget['paused'])
        self.assertEqual(work['state']['matched']['1'],'handle')
        self.assertEqual(set(work['state']['checked']),set(self.ids(1,100)))
        self.assertEqual(budget['posts'],self.ids(1,150))
        self.assertEqual(work['data']['posts'][0]['tid'],'1')
        lookup.reset_mock()
        publish.publish(self.work(self.ids(151,50)),{'handle':'9'},budget)
        lookup.assert_not_called()

    @patch('publish.save')
    @patch('publish.push')
    @patch('publish.lookup',return_value=[])
    def test_legacy_same_day_reservation_blocks_lookups(self,lookup,*_):
        today=publish.dt.datetime.now(publish.dt.timezone.utc).date().isoformat()
        publish.publish(self.work(['1']),{},dict(postDay=today))
        lookup.assert_not_called()

    @patch('publish.save')
    @patch('publish.push')
    @patch('publish.lookup',return_value=[])
    def test_budget_resets_next_utc_day(self,lookup,*_):
        budget={'postDay':'2000-01-01','posts':self.ids(1,500)}
        publish.publish(self.work(self.ids(501,120)),{},budget)
        self.assertEqual([len(batch) for batch in self.lookup_ids(lookup)],[100,20])
        self.assertEqual(budget['posts'],self.ids(501,120))

    def test_roster(self):
        seed=refresh.seed()
        self.assertEqual(len(seed['members']),533)
        self.assertEqual(len({h.lower() for m in seed['members'] for h in m['ac']}),971)
        sanders=next(m for m in seed['members'] if m['b']=='S000033')
        self.assertEqual(sanders['m'],'Bernie Sanders')

    @patch('publish.save')
    @patch('publish.push')
    @patch('publish.lookup',side_effect=PermissionError('401'))
    def test_denied_mapping(self,lookup,*_):
        budget={'mapping':0}
        with self.assertRaises(PermissionError):
            publish.map_accounts(refresh.load(publish.ACCOUNTS,{}),budget)
        self.assertEqual(budget['mapping'],0)
        self.assertEqual(lookup.call_count,1)

    @patch('publish.save')
    @patch('publish.push')
    @patch('publish.lookup')
    def test_free_only(self,lookup,*_):
        work=dict(data=dict(members=[],posts=[],meta={'dataDate':'2026-12-22'}),notes={},targets=['1'],state=dict(matched={}))
        publish.publish(work,{},dict(paused=True))
        lookup.assert_not_called()
