from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.calendar_plan.models import PlannedPost
from apps.insights.models import Insight, RetentionPoint
from apps.library.models import Hook, Lesson, Template
from apps.media.models import File, Link
from apps.parts.models import Part, Prompt
from apps.profile.models import Profile
from apps.scripts.models import Script, ScriptRow
from apps.videos.models import Bookmark, Tag, Video


class Command(BaseCommand):
    help = "Seed realistic Content Studio demo data for testing and preview."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing demo/studio records before seeding.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options["reset"]:
            Bookmark.objects.all().delete()
            PlannedPost.objects.all().delete()
            RetentionPoint.objects.all().delete()
            Insight.objects.all().delete()
            Hook.objects.all().delete()
            Template.objects.all().delete()
            Lesson.objects.all().delete()
            Link.all_objects.all().delete()
            File.all_objects.all().delete()
            Prompt.objects.all().delete()
            Part.all_objects.all().delete()
            ScriptRow.objects.all().delete()
            Script.objects.all().delete()
            Video.all_objects.all().delete()
            Tag.objects.all().delete()
            Profile.objects.all().delete()

        if Video.all_objects.exists() and not options["reset"]:
            self.stdout.write(
                self.style.WARNING(
                    "Demo data already exists. Run with --reset to wipe and re-seed."
                )
            )
            return

        now = timezone.now()

        # 1. Profile
        profile = Profile.get_solo()
        profile.name = "Aarav Patel"
        profile.languages = ["en", "gu", "hi"]
        profile.theme = Profile.THEME_SYSTEM
        profile.timezone = "Asia/Kolkata"
        profile.save()

        # 2. Tags
        tag_names = ["AI Tools", "Reels", "Lighting", "Hooks", "Workflow", "Gujarati"]
        tags = {name: Tag.objects.get_or_create(name=name)[0] for name in tag_names}

        # 3. Videos
        v1 = Video.objects.create(
            title="3 Lighting Tricks That Make Any Reel Look Cinematic",
            topic="Home studio lighting setup using one softbox",
            goal="Saves",
            platform="Instagram",
            status=Video.STATUS_READY,
            planned_at=now + timedelta(days=2),
            audio_ok=True,
            text_ok=True,
        )
        v1.tags.add(tags["Reels"], tags["Lighting"])

        v2 = Video.objects.create(
            title="How I Write 5 Hooks in 10 Minutes (Gu + Hi + En)",
            topic="Multilingual hook framework for short-form creators",
            goal="Shares",
            platform="Instagram",
            status=Video.STATUS_EDITING,
            planned_at=now + timedelta(days=5),
            audio_ok=True,
            text_ok=False,
        )
        v2.tags.add(tags["Hooks"], tags["Gujarati"], tags["Workflow"])

        v3 = Video.objects.create(
            title="AI B-Roll Prompts That Actually Match Your Script",
            topic="Prompt structure for consistent 8-second AI clips",
            goal="Views",
            platform="YouTube",
            status=Video.STATUS_PROMPTS,
            planned_at=now + timedelta(days=8),
            audio_ok=False,
            text_ok=False,
        )
        v3.tags.add(tags["AI Tools"], tags["Workflow"])

        v4 = Video.objects.create(
            title="Morning Desk Setup Tour in 25 Seconds",
            topic="Minimalist desk tour with warm color grading",
            goal="Views",
            platform="Instagram",
            status=Video.STATUS_POSTED,
            planned_at=now - timedelta(days=4),
            posted_at=now - timedelta(days=4),
            audio_ok=True,
            text_ok=True,
        )
        v4.tags.add(tags["Reels"], tags["Lighting"])

        v5 = Video.objects.create(
            title="Why 70% of Viewers Leave in the First 3 Seconds",
            topic="Fixing slow intros with visual pattern interrupts",
            goal="Saves",
            platform="Instagram",
            status=Video.STATUS_POSTED,
            planned_at=now - timedelta(days=10),
            posted_at=now - timedelta(days=10),
            audio_ok=True,
            text_ok=True,
        )
        v5.tags.add(tags["Hooks"], tags["Reels"])

        v6 = Video.objects.create(
            title="Weekly Content Batching System for Solo Creators",
            topic="Plan, script, shoot, and schedule in 4 hours",
            goal="Saves",
            platform="YouTube",
            status=Video.STATUS_IDEA,
            planned_at=now + timedelta(days=12),
        )
        v6.tags.add(tags["Workflow"])

        # 4. Scripts & Rows (EN, GU, HI)
        s1_en = Script.objects.create(
            video=v1,
            language="en",
            version=2,
            is_final=True,
            hook="Stop buying expensive lights—move your softbox 45 degrees.",
            caption="Save these 3 lighting tweaks before your next reel shoot.",
            cta="Comment LIGHT for my gear list.",
        )
        ScriptRow.objects.bulk_create([
            ScriptRow(
                script=s1_en,
                order=0,
                start_s=0,
                end_s=3,
                voice="Stop buying expensive lights—just move your lamp 45 degrees.",
                screen_text="3 Lighting Tricks",
                visual="Side-by-side flat vs 45-degree key light",
                sound="Whoosh + crisp snap",
            ),
            ScriptRow(
                script=s1_en,
                order=1,
                start_s=3,
                end_s=10,
                voice="Angle your key light slightly above eye level for natural shadows.",
                screen_text="1. 45° Key Light",
                visual="Overhead diagram + subject face close-up",
                sound="Soft ambient beat",
            ),
            ScriptRow(
                script=s1_en,
                order=2,
                start_s=10,
                end_s=18,
                voice="Add a warm practical lamp behind you to separate from the wall.",
                screen_text="2. Warm Rim / Practical",
                visual="Turn on warm desk lamp in background",
                sound="Warm chime",
            ),
        ])

        s1_gu = Script.objects.create(
            video=v1,
            language="gu",
            version=1,
            is_final=False,
            hook="મોંઘી લાઇટ ખરીદવાનું બંધ કરો—ફક્ત 45 ડિગ્રી એંગલ બદલો.",
            caption="તમારી આગામી રીલ માટે આ 3 લાઇટિંગ ટિપ્સ સાચવી લો.",
            cta="ગિયર લિસ્ટ માટે LIGHT કોમેન્ટ કરો.",
        )
        ScriptRow.objects.create(
            script=s1_gu,
            order=0,
            start_s=0,
            end_s=4,
            voice="મોંઘી લાઇટ ખરીદવાનું બંધ કરો—ફક્ત લાઇટનો એંગલ 45 ડિગ્રી કરો.",
            screen_text="3 લાઇટિંગ ટ્રિક્સ",
            visual="Before/after studio shot",
            sound="Crisp snap",
        )

        s1_hi = Script.objects.create(
            video=v1,
            language="hi",
            version=1,
            is_final=False,
            hook="महंगी लाइट्स खरीदना बंद करें—बस एंगल 45 डिग्री बदलें।",
            caption="अगली रील से पहले ये 3 लाइटिंग ट्रिक्स सेव करें।",
            cta="लिस्ट के लिए LIGHT कमेंट करें।",
        )
        ScriptRow.objects.create(
            script=s1_hi,
            order=0,
            start_s=0,
            end_s=4,
            voice="महंगी लाइट्स मत खरीदिए, बस अपनी लाइट को 45 डिग्री पर रखें।",
            screen_text="3 लाइटिंग ट्रिक्स",
            visual="Side-by-side comparison",
            sound="Whoosh",
        )

        s2_en = Script.objects.create(
            video=v2,
            language="en",
            version=1,
            is_final=True,
            hook="Most creators spend 2 hours on a hook. Here is a 10-minute formula.",
            caption="Steal my 3-part hook checklist for En, Gu & Hi reels.",
            cta="Save this for your next scripting session.",
        )
        ScriptRow.objects.create(
            script=s2_en,
            order=0,
            start_s=0,
            end_s=3,
            voice="Most creators spend two hours on one hook. Try this 10-minute formula.",
            screen_text="5 Hooks in 10 Min",
            visual="Timer overlay + notebook",
            sound="Clock tick + pop",
        )

        # 5. Parts & Prompts
        p1 = Part.objects.create(
            video=v1,
            order=1,
            duration_s=8,
            status=Part.STATUS_DONE,
            problem_notes="Looks great after color grading.",
        )
        p2 = Part.objects.create(
            video=v1,
            order=2,
            duration_s=8,
            status=Part.STATUS_DONE,
            problem_notes="",
        )
        p3 = Part.objects.create(
            video=v2,
            order=1,
            duration_s=6,
            status=Part.STATUS_EDITING,
            problem_notes="Need sharper B-roll transition at 2.5s.",
        )
        p4 = Part.objects.create(
            video=v3,
            order=1,
            duration_s=8,
            status=Part.STATUS_GENERATING,
            problem_notes="Hand motion slightly distorted on v1.",
        )

        Prompt.objects.create(
            part=p1,
            kind=Prompt.KIND_COVER,
            version=1,
            text="Warm minimalist creator desk, dramatic 45-degree softbox key light, shallow depth of field, 9:16 vertical",
            tool="Flux",
            result_note="Clean composition, high contrast for title.",
        )
        Prompt.objects.create(
            part=p4,
            kind=Prompt.KIND_GENERATE,
            version=2,
            text="Overhead shot of creator writing hooks in a cream notebook, warm morning sunlight, 24fps cinematic",
            tool="Runway Gen-3",
            result_note="v2 fixed pen grip.",
        )

        # 6. Files & Links (cover + Drive assets)
        cover1 = File.objects.create(
            video=v1,
            part=p1,
            kind=File.KIND_IMAGE,
            role=File.ROLE_OUTPUT,
            external_url="https://picsum.photos/seed/lighting1/720/1280",
            size=420_000,
            mime="image/jpeg",
            language="en",
            original_name="lighting_cover.jpg",
            upload_status=File.UPLOAD_COMPLETED,
            uploaded_bytes=420_000,
        )
        v1.cover = cover1
        v1.save(update_fields=["cover"])

        cover4 = File.objects.create(
            video=v4,
            kind=File.KIND_IMAGE,
            role=File.ROLE_ASSET,
            external_url="https://picsum.photos/seed/desk4/720/1280",
            size=380_000,
            mime="image/jpeg",
            language="en",
            original_name="desk_tour_cover.jpg",
            upload_status=File.UPLOAD_COMPLETED,
            uploaded_bytes=380_000,
        )
        v4.cover = cover4
        v4.save(update_fields=["cover"])

        File.objects.create(
            video=v1,
            part=p1,
            kind=File.KIND_VIDEO,
            role=File.ROLE_OUTPUT,
            external_url="https://drive.google.com/file/d/demo-lighting-reel/view",
            size=18_400_000,
            mime="video/mp4",
            language="en",
            original_name="lighting_part1_output.mp4",
            upload_status=File.UPLOAD_COMPLETED,
            uploaded_bytes=18_400_000,
        )

        Link.objects.create(
            video=v1,
            kind=Link.KIND_TOOL,
            url="https://www.instagram.com/reels/",
            title="Instagram Reel Audio Reference",
        )
        Link.objects.create(
            video=v4,
            kind=Link.KIND_POSTED,
            url="https://www.instagram.com/reel/demo-desk-tour/",
            title="Live Posted Reel",
        )

        # 7. Library (Hooks, Templates, Lessons)
        h1 = Hook.objects.create(
            text="Stop doing [common mistake]—do this 5-second fix instead.",
            language="en",
            type="Contrarian",
            video=v5,
            retention_3s=76.4,
        )
        Hook.objects.create(
            text="તમે પણ આ ભૂલ કરો છો? 10 સેકન્ડમાં સુધારો.",
            language="gu",
            type="Question",
            retention_3s=68.0,
        )
        Hook.objects.create(
            text="90% लोग रील्स बनाते समय ये एक गलती करते हैं।",
            language="hi",
            type="Stat",
            retention_3s=71.2,
        )

        Template.objects.create(
            kind=Template.KIND_PROMPT,
            name="Cinematic Desk B-Roll",
            body="9:16 vertical, warm tungsten key light, shallow depth of field, slow push-in, clean cream background.",
        )
        Template.objects.create(
            kind=Template.KIND_TEXT_STYLE,
            name="Bold Coral Highlight",
            body="Plus Jakarta Sans 800, white text on #D33A45 pill, 12px padding, bottom-third safe zone.",
        )

        Lesson.objects.create(
            text="Videos with a physical movement in the first 0.8s beat static talking-head intros by +18% 3s retention.",
            video=v5,
        )
        Lesson.objects.create(
            text="Keep Gujarati on-screen captions under 6 words per cut for comfortable mobile reading.",
            video=v2,
        )

        # 8. Insights & Retention Points
        ins4 = Insight.objects.create(
            video=v4,
            language="en",
            captured_at=now - timedelta(days=1),
            views=24_800,
            avg_watch_s=16.4,
            retention_3s=69.5,
            likes=1_420,
            sends=310,
            saves=680,
        )
        for sec, pct in [(0, 100.0), (3, 69.5), (6, 58.2), (10, 49.0), (15, 41.5), (20, 35.0), (25, 28.4)]:
            RetentionPoint.objects.create(insight=ins4, second=sec, percent=pct)

        ins5 = Insight.objects.create(
            video=v5,
            language="en",
            captured_at=now - timedelta(days=2),
            views=41_200,
            avg_watch_s=19.8,
            retention_3s=76.4,
            likes=2_890,
            sends=940,
            saves=1_540,
        )
        for sec, pct in [(0, 100.0), (3, 76.4), (6, 66.0), (10, 57.5), (15, 48.2), (20, 42.1)]:
            RetentionPoint.objects.create(insight=ins5, second=sec, percent=pct)

        # 9. Bookmarks
        Bookmark.objects.create(video=v1)
        Bookmark.objects.create(video=v5)
        Bookmark.objects.create(script=s1_en)
        Bookmark.objects.create(hook=h1)

        # 10. Calendar Planned Posts
        PlannedPost.objects.create(
            video=v1,
            planned_at=now + timedelta(days=2),
            platform="Instagram",
            notes="Final check on Gujarati captions before posting at 7 PM.",
            reminder_at=now + timedelta(days=2) - timedelta(hours=2),
            status=PlannedPost.STATUS_PLANNED,
        )
        PlannedPost.objects.create(
            video=v2,
            planned_at=now + timedelta(days=5),
            platform="Instagram",
            notes="Export 1080x1920 60fps.",
            status=PlannedPost.STATUS_PLANNED,
        )
        PlannedPost.objects.create(
            video=v3,
            planned_at=now + timedelta(days=8),
            platform="YouTube",
            notes="YouTube Shorts upload + pinned comment.",
            status=PlannedPost.STATUS_PLANNED,
        )

        self.stdout.write(
            self.style.SUCCESS(
                "Seeded Content Studio demo data: 6 videos, 4 scripts (en/gu/hi), "
                "4 parts, 2 prompts, 3 files, 2 links, 3 hooks, 2 templates, "
                "2 lessons, 2 insights, 4 bookmarks, 3 planned posts."
            )
        )
