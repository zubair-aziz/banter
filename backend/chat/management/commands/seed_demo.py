"""Seed the database with demo data (spec §9). Idempotent."""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from chat.models import Conversation, ConversationMember, Message, Reaction
from workspaces.models import Workspace, WorkspaceMembership

User = get_user_model()

USERS = [
    ("demo", "demo@banter.dev", "Demo User", "Product Manager"),
    ("alice", "alice@banter.dev", "Alice Nguyen", "Staff Engineer"),
    ("bob", "bob@banter.dev", "Bob Martinez", "Frontend Engineer"),
    ("carol", "carol@banter.dev", "Carol Osei", "Product Designer"),
]

GENERAL_MESSAGES = [
    ("demo", "Welcome to Banter HQ, everyone! :tada:"),
    ("alice", "Happy to be here. The self-hosted setup was painless."),
    ("bob", "Morning all! Coffee first, then standup."),
    ("carol", "Hey team 👋 Excited to get the new design system rolling."),
    ("demo", "Reminder: all-hands on Friday at 10am. Agenda in the doc."),
    ("alice", "I'll demo the websocket layer at the all-hands."),
    ("bob", "Can someone review my PR for the sidebar? It's a small one."),
    ("carol", "On it after lunch, @bob."),
    ("demo", "Quarterly goals are published. Feedback welcome until Thursday."),
    ("alice", "Nice — the reliability goal finally made the list."),
]

RANDOM_MESSAGES = [
    ("bob", "Hot take: tabs > spaces. Fight me."),
    ("carol", "The office plant has a name now. Say hi to Fernando 🌿"),
    ("demo", "Lunch spot suggestions for Friday?"),
    ("alice", "The ramen place near the station, easy win."),
    ("bob", "Plus one for ramen 🍜"),
    ("carol", "Weekend photo thread: drop your best shot 📷"),
    ("demo", "Fernando is thriving, whoever is watering him — thank you."),
]

ENGINEERING_MESSAGES = [
    ("alice", "Deployed the channel-layer fix to staging. Watching the graphs."),
    ("bob", "Vite HMR was flaky this morning; restarting the container fixed it."),
    ("alice", "Postgres 16 upgrade done. FTS queries are noticeably faster."),
    ("demo", "What's our story for message retention limits?"),
    ("alice", "Unbounded for now; archiving lands in phase 2."),
    ("bob", "Wrote a script to backfill reply counts, running it tonight."),
    ("alice", "Heads up: rotating the staging JWT signing key at 5pm."),
    ("bob", "CI is green again after pinning pytest-asyncio."),
]

DESIGN_MESSAGES = [
    ("carol", "New sidebar mocks are up — purple got 10% deeper."),
    ("bob", "Love the contrast on the unread badges."),
    ("carol", "Icon set v2: switching to lucide across the board."),
    ("demo", "Can we get an empty-state illustration for #search?"),
    ("carol", "Sure, sketching two options tomorrow."),
    ("carol", "Reminder: design crit moved to Wednesdays."),
]

LEADERSHIP_MESSAGES = [
    ("demo", "Hiring plan draft is in the shared folder — comments by Friday."),
    ("alice", "Budget looks fine; I flagged the infra line item."),
    ("demo", "Agreed, we can trim the managed-redis cost once self-hosting is stable."),
]

DM_MESSAGES = [
    ("demo", "Hey Alice, got 15 minutes to talk through the roadmap?"),
    ("alice", "Sure — after 2pm works."),
    ("demo", "Perfect, sending an invite."),
    ("alice", "By the way, the presence bug from yesterday is fixed."),
]

GROUP_DM_MESSAGES = [
    ("demo", "Quick sync on the release checklist?"),
    ("alice", "I'm free now."),
    ("bob", "Give me 10 minutes, wrapping up a review."),
]

THREAD_1_REPLIES = [  # on bob's PR review request in #general
    ("alice", "Looking now — left two small comments."),
    ("bob", "Fixed both, thanks for the quick turnaround!"),
    ("alice", "LGTM, approved. 🚢"),
    ("demo", "Merged. Nice work both."),
]

THREAD_2_REPLIES = [  # on alice's staging deploy in #engineering
    ("bob", "Error rate looks flat so far."),
    ("alice", "P95 latency dropped ~12% too."),
    ("demo", "Great — promote it to prod tomorrow morning."),
]


class Command(BaseCommand):
    help = "Seed demo users, workspace, channels, and messages (idempotent)."

    def handle(self, *args, **options):
        users = {}
        for username, email, display_name, title in USERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": email,
                    "display_name": display_name,
                    "title": title,
                },
            )
            if created:
                user.set_password("password123")
                user.save(update_fields=["password"])
            users[username] = user

        demo, alice, bob, carol = (users[u] for u in ("demo", "alice", "bob", "carol"))

        workspace, ws_created = Workspace.objects.get_or_create(
            slug="banter-hq", defaults={"name": "Banter HQ", "owner": demo}
        )
        for user, role in [
            (demo, "owner"),
            (alice, "admin"),
            (bob, "member"),
            (carol, "member"),
        ]:
            WorkspaceMembership.objects.get_or_create(
                workspace=workspace, user=user, defaults={"role": role}
            )

        # general + random come from the workspace post_save signal.
        def channel(name, conv_type, description="", members=()):
            conv, _ = Conversation.objects.get_or_create(
                workspace=workspace,
                name=name,
                type=conv_type,
                defaults={"description": description, "created_by": demo},
            )
            for member in members:
                ConversationMember.objects.get_or_create(conversation=conv, user=member)
            return conv

        everyone = [demo, alice, bob, carol]
        general = channel("general", "public", members=everyone)
        random_ch = channel("random", "public", members=everyone)
        engineering = channel(
            "engineering", "public", "Ship it. Then fix it.", everyone
        )
        design = channel(
            "design", "public", "Pixels, palettes, and polish.", everyone
        )
        leadership = channel(
            "leadership", "private", "Leadership-only discussions.", [demo, alice]
        )

        def dm(conv_type, participants):
            key = Conversation.build_dm_key(workspace.id, [u.id for u in participants])
            conv, _ = Conversation.objects.get_or_create(
                dm_key=key,
                defaults={
                    "workspace": workspace,
                    "type": conv_type,
                    "created_by": demo,
                },
            )
            for member in participants:
                ConversationMember.objects.get_or_create(conversation=conv, user=member)
            return conv

        dm_demo_alice = dm("dm", [demo, alice])
        group_dm = dm("group_dm", [demo, alice, bob])

        created_count = 0

        def post(conv, sender_name, content, parent=None):
            nonlocal created_count
            message, created = Message.objects.get_or_create(
                conversation=conv,
                sender=users[sender_name],
                content=content,
                parent=parent,
                defaults={},
            )
            if created:
                created_count += 1
            return message, created

        def seed_messages(conv, items):
            return [post(conv, sender, content)[0] for sender, content in items]

        general_msgs = seed_messages(general, GENERAL_MESSAGES)
        seed_messages(random_ch, RANDOM_MESSAGES)
        engineering_msgs = seed_messages(engineering, ENGINEERING_MESSAGES)
        seed_messages(design, DESIGN_MESSAGES)
        seed_messages(leadership, LEADERSHIP_MESSAGES)
        seed_messages(dm_demo_alice, DM_MESSAGES)
        seed_messages(group_dm, GROUP_DM_MESSAGES)

        # One @mention of demo (idempotent: notification only on first creation).
        mention_msg, mention_created = post(
            general, "alice", "@demo can you share the all-hands agenda link here?"
        )
        if mention_created:
            from chat.mentions import notify_for_message

            notify_for_message(mention_msg)

        # Threads on two messages.
        def seed_thread(parent, replies):
            for sender, content in replies:
                post(parent.conversation, sender, content, parent=parent)
            live = parent.replies.filter(is_deleted=False)
            parent.reply_count = live.count()
            parent.last_reply_at = (
                live.order_by("-created_at").values_list("created_at", flat=True).first()
            )
            parent.save(update_fields=["reply_count", "last_reply_at"])

        seed_thread(general_msgs[6], THREAD_1_REPLIES)  # bob's PR request
        seed_thread(engineering_msgs[0], THREAD_2_REPLIES)  # alice's deploy

        # Reactions from various users.
        reactions = [
            (general_msgs[0], alice, "🎉"),
            (general_msgs[0], bob, "🎉"),
            (general_msgs[0], carol, "❤️"),
            (general_msgs[4], bob, "👍"),
            (general_msgs[4], carol, "👍"),
            (general_msgs[6], alice, "👍"),
            (engineering_msgs[0], bob, "🎉"),
            (engineering_msgs[2], demo, "👍"),
            (engineering_msgs[7], demo, "🎉"),
        ]
        random_msgs = list(
            Message.objects.filter(conversation=random_ch, parent__isnull=True).order_by(
                "created_at"
            )
        )
        if random_msgs:
            reactions += [
                (random_msgs[0], alice, "😂"),
                (random_msgs[1], demo, "❤️"),
                (random_msgs[1], bob, "😂"),
            ]
        design_msgs = list(
            Message.objects.filter(conversation=design, parent__isnull=True).order_by(
                "created_at"
            )
        )
        if design_msgs:
            reactions.append((design_msgs[0], demo, "👍"))
        for message, user, emoji in reactions:
            Reaction.objects.get_or_create(message=message, user=user, emoji=emoji)

        total_messages = Message.objects.filter(
            conversation__workspace=workspace
        ).count()
        self.stdout.write(self.style.SUCCESS("Seed complete."))
        self.stdout.write(f"  Workspace: {workspace.name} (slug={workspace.slug})")
        self.stdout.write(
            "  Users: demo (owner), alice (admin), bob, carol — password: password123"
        )
        self.stdout.write(
            "  Channels: general, random, engineering, design, leadership (private)"
        )
        self.stdout.write(
            f"  Messages in workspace: {total_messages} ({created_count} new this run)"
        )
        self.stdout.write("  DMs: demo<->alice, group DM demo/alice/bob")
        self.stdout.write("  Login at http://localhost:5185 with demo / password123")
