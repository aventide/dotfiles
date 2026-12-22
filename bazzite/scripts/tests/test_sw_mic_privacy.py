#!/usr/bin/python3
"""Simulated recording and stream events: no live PipeWire or Superwhisper."""
import importlib.util
from importlib.machinery import SourceFileLoader
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

path = Path(__file__).resolve().parents[2] / "config/superwhisper/sw-mic-privacy"
sys.dont_write_bytecode = True
loader = SourceFileLoader("sw_mic_privacy", str(path))
module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
loader.exec_module(module)

SELF_PID, OTHER_PID = 500, 900
MIC, SPEAKER, APP_OUTPUT = 10, 11, 12


class Process:
    def __init__(self):
        self.code, self.killed = None, False

    def poll(self):
        return self.code

    def kill(self):
        self.killed = True


class Simulation(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.record = Path(directory.name) / "sub/state.json"
        self.now, self.sent, self.warnings, self.daemon_alive = 0.0, [], [], True
        self.hard_muted = []
        clock = patch.object(module.time, "monotonic", lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)
        self.start_guard()

    def start_guard(self, cookie=1):
        self.objects, self.next_link = {}, 1000
        self.guard = module.Guard(
            module.Records(self.record), self.command, belongs=lambda pid: pid == SELF_PID,
            daemon=lambda: self.daemon_alive, warn=self.warnings.append)
        self.connect(cookie)

    def connect(self, cookie=1):
        self.guard.graph_event([
            {"id": 0, "type": "PipeWire:Interface:Core", "info": {"cookie": cookie, "props": {}}},
            self.node(MIC, 10, "Audio/Source"), self.node(SPEAKER, 11, "Audio/Sink"),
            self.node(APP_OUTPUT, 12, "Stream/Output/Audio")])

    def command(self, object_id, name, value):
        process = Process()
        if name == "mute":
            self.hard_muted.append(object_id)
        else:
            self.sent.append((object_id, value, process))
        return process

    def node(self, object_id, serial, media_class, soft=False, mute=False, **props):
        props = {key.replace("_", "."): value for key, value in props.items()}
        item = {"id": object_id, "type": "PipeWire:Interface:Node", "info": {
            "props": {"object.serial": serial, "media.class": media_class, **props},
            "params": {"Props": [{"mute": mute, "softMute": soft}, {"params": []}]}}}
        self.objects[object_id] = item
        return item

    def stream(self, object_id, serial, source=MIC, pid=OTHER_PID, **props):
        client = object_id + 5000
        self.guard.graph_event([{"id": client, "type": "PipeWire:Interface:Client",
                                 "info": {"props": {"pipewire.sec.pid": pid}}}])
        self.guard.graph_event([self.node(object_id, serial, module.CAPTURE, client_id=client, **props)])
        if source is not None:
            self.link(object_id, source)
        self.tick()

    def link(self, object_id, source):
        self.next_link += 1
        self.guard.graph_event([{"id": self.next_link, "type": "PipeWire:Interface:Link", "info": {
            "output-node-id": source, "input-node-id": object_id, "props": {}}}])
        return self.next_link

    def remove(self, object_id):
        self.guard.graph_event([{"id": object_id, "info": None}])

    def tick(self, seconds=0.0):
        self.now += seconds
        self.guard.reconcile(self.now)

    def state(self, name):
        self.guard.status_event(name)
        self.tick()

    def apply(self):
        """PipeWire carries out everything sent so far, and reports it."""
        for object_id, muted, process in self.sent:
            if process.code is None and not process.killed:
                process.code = 0
                if object_id in self.objects:
                    self.objects[object_id]["info"]["params"]["Props"][0]["softMute"] = muted
                    self.guard.graph_event([self.objects[object_id]])
        self.tick()

    def commands(self):
        result = [(object_id, muted) for object_id, muted, _ in self.sent]
        self.sent = []
        return result

    def saved(self):
        return set(json.loads(self.record.read_text())["serials"]) if self.record.exists() else set()

    # Normal operation

    def test_mutes_others_but_not_superwhisper_then_restores(self):
        self.stream(20, 200)
        self.stream(21, 201)
        self.state("idle")
        self.assertEqual(self.commands(), [])
        self.state("recording")
        self.stream(22, 202, pid=SELF_PID, node_name="superwhisper-capture")
        self.assertEqual(self.saved(), {200, 201})
        self.apply()
        self.assertEqual(self.commands(), [(20, True), (21, True)])
        self.state("transcribing")
        self.apply()
        self.assertEqual(self.commands(), [(20, False), (21, False)])
        self.assertEqual((self.guard.owned, self.saved()), (set(), set()))
        self.assertEqual(self.warnings, [])

    def test_starts_while_already_dictating(self):
        self.guard.status_event("recording")
        self.stream(20, 200)
        self.assertEqual(self.commands(), [(20, True)])

    def test_duplicate_states_send_nothing_more(self):
        self.stream(20, 200)
        self.state("recording")
        self.state("recording")
        self.tick()
        self.apply()
        self.state("recording")
        self.assertEqual(self.commands(), [(20, True)])

    def test_stream_joining_mid_dictation_is_muted_before_it_is_linked(self):
        self.state("recording")
        self.stream(20, 200, source=None)
        self.assertEqual(self.commands(), [(20, True)])

    def test_any_change_mid_dictation_silences_again(self):
        # A volume or mute write makes the stream audible, even if it leaves
        # every reported value, softMute included, as it was.
        self.stream(20, 200)
        self.state("recording")
        self.apply()
        self.commands()
        self.guard.graph_event([self.objects[20]])
        self.tick()
        self.apply()
        self.assertEqual(self.commands(), [(20, True)])
        self.tick()
        self.assertEqual(self.commands(), [])

    def test_change_while_muting_silences_again(self):
        self.stream(20, 200)
        self.state("recording")
        self.guard.graph_event([self.objects[20]])
        self.apply()
        self.apply()
        self.tick()
        self.assertEqual(self.commands(), [(20, True), (20, True)])

    def test_silence_is_reasserted_periodically(self):
        self.stream(20, 200)
        self.state("recording")
        self.apply()
        self.tick(0.5)
        self.assertEqual(len(self.commands()), 1)
        self.tick(0.6)
        self.assertEqual(self.commands(), [(20, True)])

    # Which streams are microphones

    def test_monitors_app_audio_and_filters_are_left_alone(self):
        self.state("recording")
        self.stream(23, 203, source=None, stream_capture_sink="true")
        self.stream(24, 204, **{"node.link-group": "echo-cancel-1"})
        self.assertEqual(self.commands(), [])
        self.state("idle")
        self.stream(20, 200, source=SPEAKER)
        self.stream(21, 201, source=APP_OUTPUT)
        self.state("recording")
        self.assertEqual(self.commands(), [])

    def test_moving_between_microphone_and_monitor(self):
        self.state("recording")
        self.stream(20, 200)
        self.apply()
        self.remove(self.next_link)
        self.link(20, SPEAKER)
        self.tick()
        self.apply()
        self.assertEqual(self.commands(), [(20, True), (20, False)])
        self.link(20, MIC)
        self.tick()
        self.assertEqual(self.commands(), [(20, True)])

    # Ownership and identity

    def user_mutes(self, object_id, muted):
        self.objects[object_id]["info"]["params"]["Props"][0]["mute"] = muted
        self.guard.graph_event([self.objects[object_id]])
        self.tick()

    def test_user_muted_stream_is_never_written_to(self):
        self.stream(20, 200, mute=True)
        self.state("recording")
        self.tick(5)
        self.state("idle")
        self.assertEqual((self.commands(), self.saved()), ([], set()))

    def test_user_unmuting_mid_dictation_is_silenced(self):
        self.stream(20, 200, mute=True)
        self.state("recording")
        self.user_mutes(20, False)
        self.assertEqual(self.commands(), [(20, True)])

    def test_user_muting_mid_dictation_is_kept(self):
        self.stream(20, 200)
        self.state("recording")
        self.apply()
        self.commands()
        self.user_mutes(20, True)
        self.state("idle")
        self.assertEqual((self.commands(), self.saved()), ([], set()))

    def test_user_muting_during_restore_is_reinstated(self):
        self.stream(20, 200)
        self.state("recording")
        self.apply()
        self.state("idle")
        self.user_mutes(20, True)
        self.apply()
        self.assertEqual(self.hard_muted, [20])

    def test_ambiguous_identity_is_left_alone_with_one_warning(self):
        self.stream(20, 200, node_name="superwhisper-capture")
        self.state("recording")
        self.tick()
        self.assertEqual(self.commands(), [])
        self.assertEqual(len(self.warnings), 1)

    def test_self_reported_pid_is_not_proof(self):
        self.state("recording")
        self.stream(20, 200, application_process_id=SELF_PID)
        self.assertEqual(self.commands(), [(20, True)])

    def test_warns_when_superwhisper_capture_is_missing(self):
        self.state("recording")
        self.tick(2)
        self.tick(2)
        self.assertEqual(len(self.warnings), 1)

    def test_no_warning_when_the_capture_ends_before_the_state(self):
        self.state("recording")
        self.stream(22, 202, pid=SELF_PID)
        self.tick(5)
        self.remove(22)
        self.tick(5)
        self.assertEqual(self.warnings, [])

    def test_reused_node_id_is_not_restored(self):
        self.stream(20, 200)
        self.state("recording")
        self.apply()
        self.commands()
        self.remove(20)
        self.guard.graph_event([self.node(20, 300, module.CAPTURE, soft=True, client_id=5020)])
        self.state("idle")
        self.assertEqual(self.commands(), [])
        self.assertEqual(self.saved(), set())

    # Failures

    def test_failed_mute_warns_once_and_retries(self):
        self.stream(20, 200)
        self.state("recording")
        self.sent[0][2].code = 1
        self.tick(1.1)
        self.tick(1)
        self.assertEqual(self.commands(), [(20, True), (20, True)])
        self.tick(1.1)
        self.assertEqual(sum("could not mute" in w for w in self.warnings), 1)

    def test_failed_restore_keeps_its_record_until_it_succeeds(self):
        self.stream(20, 200)
        self.state("recording")
        self.apply()
        self.state("idle")
        self.sent[-1][2].code = 1
        self.tick(1.1)
        self.assertEqual(self.saved(), {200})
        self.tick(1)
        self.apply()
        self.assertEqual(self.commands(), [(20, True), (20, False), (20, False)])
        self.assertEqual(self.saved(), set())

    def test_quick_stop_waits_for_the_mute_in_flight(self):
        self.stream(20, 200)
        self.state("recording")
        self.state("idle")
        self.assertEqual(self.commands(), [(20, True)])
        self.assertEqual(self.saved(), {200})

    def test_quick_stop_restores_after_the_mute_lands(self):
        self.stream(20, 200)
        self.state("recording")
        self.state("idle")
        self.apply()
        self.apply()
        self.assertEqual(self.commands(), [(20, True), (20, False)])
        self.assertEqual(self.saved(), set())

    def test_lost_status_keeps_protecting_until_exit_is_confirmed(self):
        self.stream(20, 200)
        self.state("recording")
        self.apply()
        for lost in (None, "stopped", "unheard-of"):
            self.state(lost)
        self.stream(21, 201)
        self.apply()
        self.assertEqual(self.commands(), [(20, True), (21, True)])
        self.daemon_alive = False
        self.guard.check_exit()
        self.tick()
        self.assertEqual(self.commands(), [(20, False), (21, False)])

    def test_unknown_state_at_startup_changes_nothing(self):
        self.stream(20, 200)
        self.state("stopped")
        self.assertEqual(self.commands(), [])

    # Restarts

    def interrupted(self, cookie):
        self.stream(20, 200)
        self.state("recording")
        self.apply()
        self.commands()
        self.start_guard(cookie)
        self.stream(20, 200, soft=True)
        self.stream(21, 201, soft=True)

    def test_restarted_helper_waits_for_state_then_restores_only_its_streams(self):
        self.interrupted(cookie=1)
        self.assertEqual(self.commands(), [])
        self.state("idle")
        self.assertEqual(self.commands(), [(20, False)])

    def test_restarted_helper_continues_mid_dictation(self):
        self.interrupted(cookie=1)
        self.state("recording")
        self.assertEqual(self.commands(), [(20, True), (21, True)])
        self.assertEqual(self.saved(), {200, 201})

    def test_records_from_another_pipewire_server_are_discarded(self):
        self.interrupted(cookie=2)
        self.state("idle")
        self.assertEqual(self.commands(), [])
        self.assertEqual(self.saved(), set())

    def test_pipewire_reconnect_keeps_records(self):
        self.stream(20, 200)
        self.state("recording")
        self.apply()
        self.commands()
        self.guard.disconnected()
        self.state("idle")
        self.assertEqual(self.saved(), {200})
        self.connect()
        self.stream(20, 200, soft=True)
        self.assertEqual(self.commands(), [(20, False)])

    def test_corrupt_record_is_ignored(self):
        self.record.parent.mkdir(exist_ok=True)
        for content in ("{", "[]", '{"cookie": 1, "serials": ["x"]}'):
            self.record.write_text(content)
            self.assertEqual(module.Records(self.record).load(), (None, set()))


class JsonStreamTests(unittest.TestCase):
    def test_documents_split_anywhere(self):
        data = '[{"a": "]\\n"}]\n{"b": "é"}\n[1]\n'.encode()
        for size in range(1, len(data) + 1):
            seen = []
            stream = module.JsonStream(seen.append)
            for start in range(0, len(data), size):
                stream.feed(data[start:start + size])
            stream.feed(b"\n[2]")
            self.assertEqual(seen, [[{"a": "]\n"}], {"b": "é"}, [1], [2]])


if __name__ == "__main__":
    unittest.main()
