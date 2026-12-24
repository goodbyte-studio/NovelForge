"""Synthetic writer workflows and regression checks for planning integrity."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from tests import require_isolation

require_isolation()
from novelforge import docxio, mapmaker, mapstory, storygraph, structures
from novelforge.project import Project
from novelforge.ui.dialogs import OutlineWindow, TimelineWindow
from novelforge.ui.storyviews import IdeaInboxWindow


class PlanningIntegrity(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="nf_planning_")
        self.addCleanup(self.temp.cleanup)
        self.p = Project.create("Plan", parent=Path(self.temp.name))
        self.chapter = self.p.data.ordered_chapters()[0]
        self.scene = self.p.data.scenes_in(self.chapter.id)[0]

    def reopen(self):
        self.p.save()
        self.p = Project.open(self.p.root)

    def test_clear_archived_beat_and_switch_framework(self):
        original = self.p.data.structure
        beat = self.p.data.beats[0]
        key = beat.key
        beat.answer = "Old opening plan"
        beat.scene_ids = [self.scene.id]
        beat.done = True
        self.p.mark_dirty()
        self.reopen()
        beat = self.p.data.beat(key)
        beat.answer = ""
        beat.scene_ids = []
        beat.done = False
        self.p.mark_dirty()
        self.reopen()
        other = next(structures.key_for_name(name) for name in structures.framework_names()
                     if structures.key_for_name(name) != original)
        self.p.apply_structure(other)
        self.p.apply_structure(original)
        self.reopen()
        beat = self.p.data.beat(key)
        self.assertEqual((beat.answer, beat.scene_ids, beat.done), ("", [], False))

    def test_delete_research_targets_preserves_note_and_idea_and_undo(self):
        character = self.p.add_entity("character", "Ada")
        note = self.p.add_note("Research", "research", "The original research text")
        targets = [character.id, self.scene.id, self.chapter.id]
        self.p.set_note_links(note.id, targets)
        ideas = [self.p.add_idea("Keep this idea for later") for _ in targets]
        for idea, target in zip(ideas, targets):
            self.p.set_idea_status(idea.id, "placed", target)
        self.p.save()
        with self.p.action("remove Ada"):
            self.p.delete_entity(character.id)
        self.assertEqual(self.p.data.note(note.id).links, targets[1:])
        self.assertEqual(self.p.data.idea(ideas[0].id).status, "new")
        self.assertEqual(self.p.data.idea(ideas[0].id).target_id, "")
        self.assertTrue(self.p.undo())
        self.assertEqual(self.p.data.note(note.id).links, targets)
        self.assertEqual(self.p.data.idea(ideas[0].id).target_id, character.id)
        self.assertTrue(self.p.redo())
        self.p.delete_chapter(self.chapter.id)
        self.reopen()
        self.assertEqual(self.p.data.note(note.id).links, [])
        self.assertIn("The original research text",
                      docxio.read_prose(self.p.abs(note.docx)))
        for idea in ideas:
            stored = self.p.data.idea(idea.id)
            self.assertEqual((stored.status, stored.target_id), ("new", ""))
            self.assertEqual(stored.text, idea.text)

    def test_timeline_date_edit_visible_before_and_after_reload(self):
        first = self.p.add_event("First", "Day 1")
        second = self.p.add_event("Second", "Day 2")
        first.story_date = "Day 3"  # the binder inspector's direct mutation
        self.p.mark_dirty()
        self.assertEqual([event.id for event in self.p.ordered_events()],
                         [second.id, first.id])
        self.reopen()
        self.assertEqual([event.id for event in self.p.ordered_events()],
                         [second.id, first.id])
        self.assertEqual(self.p.data.events[0].sort_key, 3)
        self.assertTrue(self.p.write_timeline_doc().is_file())

    def test_cancel_new_timeline_event_creates_no_placeholder(self):
        timeline = SimpleNamespace(project=self.p, tree=Mock(), _refresh=Mock(),
                                   on_change=Mock(), _edit=Mock())
        with patch("novelforge.ui.dialogs._EventDialog") as dialog:
            dialog.return_value.show.return_value = False
            TimelineWindow._add(timeline)
            self.assertEqual(self.p.data.events, [])
            timeline.on_change.assert_not_called()
            dialog.return_value.show.return_value = True
            TimelineWindow._add(timeline)
        self.assertEqual(len(self.p.data.events), 1)
        timeline.on_change.assert_called_once()
        self.reopen()
        self.assertEqual(len(self.p.data.events), 1)

    def test_first_beat_selected_without_user_click(self):
        window = SimpleNamespace(tree=Mock(), _on_select=Mock())
        key = self.p.data.beats[0].key
        window.tree.get_children.return_value = (key,)
        OutlineWindow._select_first_beat(window)
        window.tree.selection_set.assert_called_once_with(key)
        window._on_select.assert_called_once()

    def test_manual_idea_filing_when_no_suggestions(self):
        idea = self.p.add_idea("Quizzacious")
        self.assertEqual(self.p.suggest_placements(idea.id), [])
        duplicate = self.p.add_scene(self.chapter.id, self.scene.title)
        window = SimpleNamespace(project=self.p, _selected=lambda: idea.id,
                                 refresh=Mock(), tree=Mock(), on_change=Mock())
        with patch("novelforge.ui.storyviews.ChoiceDialog") as dialog:
            dialog.return_value.show.return_value = duplicate.id
            IdeaInboxWindow.cmd_choose_target(window)
            options = dialog.call_args.args[-1]
            labels = [label for _id, label in options]
            self.assertEqual(len(labels),len(set(labels)))
            self.assertIn(self.chapter.id, dict(options))
            self.assertIn(self.scene.id, dict(options))
            self.assertIn(duplicate.id, dict(options))
        window.on_change.assert_called_once()
        self.reopen()
        filed = self.p.data.idea(idea.id)
        self.assertEqual((filed.status, filed.target_id), ("placed", duplicate.id))
        window.project = self.p
        with patch("novelforge.ui.storyviews.ChoiceDialog") as dialog:
            dialog.return_value.show.return_value = None
            IdeaInboxWindow.cmd_choose_target(window)
            self.assertEqual(filed.target_id, duplicate.id)

    def test_world_entities_research_and_map_reopen_and_export(self):
        ada = self.p.add_entity("character", "Ada Marlow", "Protagonist")
        location = self.p.add_entity("location", "River Port")
        faction = self.p.add_entity("faction", "Harbor League")
        thread = self.p.add_entity("thread", "Missing map")
        self.scene.character_ids = [ada.id]
        self.scene.location_ids = [location.id]
        self.scene.faction_ids = [faction.id]
        self.scene.thread_ids = [thread.id]
        self.scene.pov_id = ada.id
        self.p.save_scene_text(self.scene.id, "Ada Marlow entered River Port.")
        note = self.p.add_note("Harbor facts", "research", "Harbor League charter.")
        self.p.set_note_links(note.id, [ada.id, location.id, faction.id,
                                       thread.id, self.scene.id, self.chapter.id])
        gm = mapmaker.GameMap(name="Harbor", pins=[mapmaker.Pin(
            x=100, y=100, label="River Port", entity_id=location.id)])
        path = mapmaker.save_map(self.p.folder("maps"), gm)
        self.reopen()
        self.assertEqual(mapmaker.load_map(path).pins[0].entity_id, location.id)
        self.assertEqual([n.id for n in self.p.notes_for(self.chapter.id)], [note.id])
        self.assertIn("Ada Marlow", self.p.scene_text(self.scene.id))
        graph = storygraph.build(self.p)
        self.assertIn(ada.id, graph.nodes)
        self.assertIn(location.id, graph.nodes)
        self.assertTrue(mapstory.pin_index(self.p).get(location.id))
        bible = storygraph.write_story_bible(self.p, graph)
        self.assertTrue(bible.is_file())
        self.assertGreater(bible.stat().st_size, 1000)
        report, score = storygraph.verify_project(self.p, graph)
        self.assertIn("PROJECT VERIFICATION", report)
        self.assertGreaterEqual(score, 0)
