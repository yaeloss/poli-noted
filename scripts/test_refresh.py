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

    @patch('publish.save')
    @patch('publish.push')
    @patch('publish.lookup',return_value=[])
    def test_cap(self,lookup,*_):
        work=dict(data=dict(members=[],posts=[],meta={'dataDate':'2026-12-22'}),notes={},targets=['1'],state=dict(matched={}))
        budget={}
        publish.publish(work,{},budget)
        publish.publish(work,{},budget)
        self.assertEqual(lookup.call_count,1)
        work['targets']=['1']*101
        with self.assertRaises(ValueError):
            publish.publish(work,{},budget)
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
