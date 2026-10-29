from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock,patch

from edge.prepare_crowd_examples import PLANS,SOURCE_GROUP,download_source,entry,register
from shared.incidents import sha256_file
from shared.traffic_evaluation import save_manifest,load_manifest
from shared.crowd_reference import assess_crowd_events


class CrowdExampleTests(unittest.TestCase):
    def test_no_early_warning_is_credited_as_escape_detection(self):
        clip={'labels':{'crowd':True},'crowd_onset_bounds':{'earliest':4.,'latest':5.,'end':8.5}}
        early=assess_crowd_events(clip,[{'confirmed_at':2.}])
        self.assertFalse(early['escape_window_detected']);self.assertTrue(early['escape_warning_not_raised'])
        self.assertEqual(early['early_or_normal_false_warnings'],1)
        uncertain=assess_crowd_events(clip,[{'confirmed_at':4.5}])
        self.assertFalse(uncertain['escape_window_detected']);self.assertTrue(uncertain['onset_uncertain_warning'])
        valid=assess_crowd_events(clip,[{'confirmed_at':6.}])
        self.assertTrue(valid['escape_window_detected']);self.assertFalse(valid['escape_warning_not_raised'])
        with self.assertRaisesRegex(ValueError,'bounds'):
            assess_crowd_events({**clip,'crowd_onset_bounds':{'earliest':5,'latest':4,'end':8}},[])

    def test_pinned_download_size_failure_happens_before_body_read(self):
        with TemporaryDirectory() as folder:
            response=Mock();response.__enter__=Mock(return_value=response);response.__exit__=Mock(return_value=False)
            response.headers={'Content-Length':'100000000000'}
            with self.assertRaisesRegex(ValueError,'size'):
                download_source(Path(folder)/'input.avi',Mock(return_value=response))
            response.read.assert_not_called()

    def test_excerpts_share_original_group_and_registration_preserves_review(self):
        with TemporaryDirectory() as folder:
            root=Path(folder);directory=root/'data/evaluation';directory.mkdir(parents=True)
            clips=[]
            for plan in PLANS:
                video=directory/(plan[0]+'.mp4');video.write_bytes(plan[0].encode())
                clips.append(entry(plan,video,sha256_file(video),root))
            self.assertEqual({c['source_group'] for c in clips},{SOURCE_GROUP})
            self.assertEqual(sum(c['labels']['crowd'] for c in clips),3)
            self.assertTrue(all(c['source_crop_pixels']==[0,24,320,240] for c in clips))
            path=directory/'manifest.json';save_manifest({'schema_version':1,'clips':[clips[0]]},path,root)
            original=deepcopy(load_manifest(path,root)['clips'][0])
            self.assertEqual(len(register(clips,path,root)),5)
            self.assertEqual(load_manifest(path,root)['clips'][0],original)
            before=path.read_bytes();self.assertEqual(register(clips,path,root),[]);self.assertEqual(path.read_bytes(),before)
            changed=deepcopy(clips);changed[0]['source_sha256']='0'*64
            with self.assertRaisesRegex(ValueError,'differs'):register(changed,path,root)
