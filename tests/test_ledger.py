"""Boundary cases using the real two-sided Doubao pilot (no referee starts)."""
from copy import deepcopy
from pathlib import Path
import json
import sys
import unittest
import zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'league'))
from audit import verify_replay, describe, read, COLUMNS
from match import stats
from scores import rank, paired, aggregate
from report import pair, best

class LedgerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder=ROOT/'tests/fixed-pilot/caldera/11_doubao'
        cls.info=read(folder/'summary.json')
        cls.games=[json.loads(l) for l in (folder/'games.jsonl').read_bytes().splitlines()]
        with zipfile.ZipFile(folder/'replays.zip') as z:
            cls.rep=[z.read(f'g{i}.txt') for i in range(2)]
        cls.rows=[describe(g,cls.info,{},verify_replay(data,g)) for data,g in zip(cls.rep,cls.games)]

    def test_same_label_player_by_side(self):
        self.assertEqual([r['seat'] for r in self.rows],[0,38])
        for g in self.games:
            self.assertEqual({p['name'] for p in g['players']},{'doubao'})
        self.assertNotEqual(self.info['solo'],self.info['enemy'])
        self.assertEqual(stats(self.games,self.info),self.info['results'])
        self.assertEqual(set(self.rows[0]),set(COLUMNS))
        self.assertEqual(aggregate(self.rows)['kills'],self.info['results']['solo']['kills'])

    def test_reject_enemy_with_fixed_binary(self):
        g=deepcopy(self.games)
        g[0]['players'][1]['path']=self.info['solo']
        with self.assertRaises(ValueError):stats(g,self.info)
        g=deepcopy(self.games)
        g[1]['players'][38]['path']=self.info['enemy']
        with self.assertRaises(ValueError):stats(g,self.info)

    def test_no_extra_kill_or_missing_game(self):
        g=deepcopy(self.games)
        g[1]['players'][38]['kills']+=1
        with self.assertRaises(ValueError):stats(g,self.info)
        with self.assertRaises(ValueError):stats(g[:1],self.info)
        with self.assertRaises(ValueError):stats([self.games[0],self.games[0]],self.info)

    def test_replay_tamper(self):
        data=self.rep[0]
        for before,after in [(b'LIMITS 10.000 ',b'LIMITS 20.000 '),(b'SOLO_SIDE=0',b'SOLO_SIDE=1'),
                             (b'SEED 91',b'SEED 92'),(b' DEATH ',b' UNKNOWN '),
                             (b'\nRESULT 0 ',b'\nRESULT 1 '),(b'\nA 0 ',b'\nA_ 0 ')]:
            with self.subTest(what=before):
                self.assertIn(before,data)
                with self.assertRaises(ValueError):
                    verify_replay(data.replace(before,after,1),self.games[0])

    def test_reject_mismatched_pairs(self):
        self.assertEqual(paired(self.rows,self.rows)['equal'],2)
        with self.assertRaises(ValueError):paired(self.rows,self.rows[::-1])

    def test_timeout_termination_not_lost_at_json_limit(self):
        # Superseded pre-fix pilot. Replay keeps the 21st event even though the JSON
        # fault list is capped at 20. Never merge this pilot into the competition.
        folder=ROOT/'tests/fixed-pilot/rim/11_qwen'
        info=read(folder/'summary.json')
        with zipfile.ZipFile(folder/'replays.zip') as z:
            for line in (folder/'games.jsonl').read_bytes().splitlines():
                g=json.loads(line)
                issues=verify_replay(z.read(f"g{g['id']}.txt"),g)
                row=describe(g,info,{},issues)
                self.assertEqual((row['status'],row['late'],row['faults']),('timeout_limit',20,21))
                self.assertEqual(issues[row['seat']][-1][1],'killed')

    def test_rank_and_sample_rule(self):
        s=[dict(key='a',kills=10),dict(key='b',kills=7),dict(key='c',kills=10)]
        self.assertEqual(rank(s,'kills'),dict(a=1,b=3,c=1))
        old=deepcopy(self.rows)
        old[0].update(late=1,kills=8)
        old[1].update(late=20,kills=2,status='timeout_limit')
        a,b=pair(old,self.rows)
        self.assertEqual((a['gid'],b['gid']),(1,1))
        self.assertEqual(best(old)['gid'],0)
        old[1].update(kills=8,result='胜')
        old[0]['result']='负'
        self.assertEqual(best(old)['gid'],1)

if __name__=='__main__':unittest.main()
