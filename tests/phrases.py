"""How managers and judges really talk. HELD_OUT was written after the rules, to test them rather than to build them."""
K = ["GamerBoy", "Mumbo Jumbo", "Living Big In A Tiny...", "MediaTek", "LeUltimateFails", "SANspotter", "Soup", "Ward"]

BUILT = [
    ("Cut the budget to ₹6,00,000", dict(budget=600000)), ("make it 8 lakh", dict(budget=800000)), ("Budget 12 lakh kar do", dict(budget=1200000)), ("increase the budget by 2 lakh", dict(budget=1200000)),
    ("reduce the budget by 20%", dict(budget=800000)), ("double the budget", dict(budget=2000000)), ("half the budget", dict(budget=500000)), ("back at least six creators", dict(min_creators=6)), ("Use at least 8 creators", dict(min_creators=8)),
    ("I want 10 creators minimum", dict(min_creators=10)), ("kam se kam 6 creators chahiye", dict(min_creators=6)), ("spread the money across 12 creators", dict(min_creators=12)),
    ("back no more than one creator with 1,000,000 or more followers", dict(max_big_creators=1)), ("no big creators please", dict(max_big_creators=0)), ("nobody with more than a million followers", dict(max_big_creators=0)), ("only 1 mega influencer", dict(max_big_creators=1)),
    ("buy no more than two posts from any creator", dict(max_posts_per_creator=2)), ("one post per creator", dict(max_posts_per_creator=1)), ("max 2 videos each", dict(max_posts_per_creator=2)), ("limit posts per creator to 1", dict(max_posts_per_creator=1)),
    ("spend no more than 25% of the budget on any creator", dict(max_percent_per_creator=25)), ("cap each creator at 20 percent", dict(max_percent_per_creator=20)), ("20% max per creator", dict(max_percent_per_creator=20)),
    ("don't give anyone more than ₹2 lakh", dict(max_rupees_per_creator=200000)), ("no more than 1.5 lakh per creator", dict(max_rupees_per_creator=150000)), ("Make it safer", dict(risk="safer")), ("can you take less risk?", dict(risk="safer")), ("be more aggressive", dict(risk="bolder")),
    ("Remove Mumbo Jumbo", dict(remove=["Mumbo Jumbo"])), ("MediaTek ko hata do", dict(remove=["MediaTek"])), ("replace Mumbo Jumbo with GamerBoy", dict(remove=["Mumbo Jumbo"], include=["GamerBoy"])), ("Drop GamerBoy and use at least 6 creators", dict(remove=["GamerBoy"], min_creators=6)),
    ("add SANspotter", dict(include=["SANspotter"])), ("drop Living Big In A Tiny", dict(remove=["Living Big In A Tiny..."])), ("Add cooking as a topic", dict(add_topics=["cooking"])), ("avoid politics and religion", dict(add_avoid=["politics", "religion"])), ("remove beauty", dict(remove_topics=["beauty"])),
    ("Why not GamerBoy?", dict(kind="question", creators=["GamerBoy"])), ("why 3 posts?", dict(kind="question")), ("How sure are you about 10 lakh views?", dict(kind="question")), ("Is it safe?", dict(kind="question")), ("looks good, approve it", dict(kind="approve")), ("theek hai, final kar do", dict(kind="approve")),
    ("What if the budget was 5 lakh?", dict(budget=500000)), ("Budget ₹7.5 lakh, at least 5 creators, max 2 posts each", dict(budget=750000, min_creators=5, max_posts_per_creator=2)), ("Can you use more creators?", dict(min_creators="more")),
]

HELD_OUT = [
    ("Let's go with 5 lakhs instead", dict(budget=500000)), ("I only have 7 lakh to spend", dict(budget=700000)), ("What happens if we have ₹15,00,000?", dict(budget=1500000)), ("raise it to 15L", dict(budget=1500000)), ("Rs. 4,50,000 is all we can do", dict(budget=450000)),
    ("Can we do this with ₹3 lakh?", dict(budget=300000)), ("the client just cut us to 6.5 lakh", dict(budget=650000)), ("budget ko 9 lakh karo", dict(budget=900000)), ("Bring the budget down by 3 lakh", dict(budget=700000)),
    ("Nobody should get over 30%", dict(max_percent_per_creator=30)), ("No creator should take more than 30 percent of the money", dict(max_percent_per_creator=30)), ("set the maximum share to 40%", dict(max_percent_per_creator=40)),
    ("We need a minimum of 5 influencers", dict(min_creators=5)), ("not fewer than seven creators", dict(min_creators=7)), ("I'd like at least ten different creators", dict(min_creators=10)), ("add 2 more creators", dict(min_creators=11)), ("use only 5 creators", dict(max_creators=5)), ("exactly 6 creators please", dict(min_creators=6, max_creators=6)),
    ("Not more than 1 celebrity", dict(max_big_creators=1)), ("max 1 creator above 1M followers", dict(max_big_creators=1)), ("only use small creators", dict(max_big_creators=0)), ("I don't want any big names... no huge creators", dict(max_big_creators=0)),
    ("At most 1 video per channel", dict(max_posts_per_creator=1)), ("two posts each, max", dict(max_posts_per_creator=2)), ("only one post from each creator", dict(max_posts_per_creator=1)), ("zyada se zyada 2 posts per creator", dict(max_posts_per_creator=2)),
    ("I don't want MediaTek", dict(remove=["MediaTek"])), ("ditch LeUltimateFails", dict(remove=["LeUltimateFails"])), ("swap out Mumbo Jumbo", dict(remove=["Mumbo Jumbo"])), ("Swap MediaTek for GamerBoy", dict(remove=["MediaTek"], include=["GamerBoy"])), ("please keep SANspotter", dict(include=["SANspotter"])),
    ("I'm not happy with gamerboy", dict(remove=["GamerBoy"])), ("use teen creators", dict()), ("add soup as a topic", dict(add_topics=["soup"])), ("Remove Soup", dict(remove=["Soup"])),
    ("Focus on skincare", dict(set_topics=["skincare"])), ("stay away from alcohol", dict(add_avoid=["alcohol"])), ("nothing about dieting please", dict(add_avoid=["dieting"])),
    ("Take fewer chances", dict()), ("play it safe", dict(risk="safer")), ("I'm okay with more risk", dict(risk="bolder")), ("undo that", dict(kind="undo")), ("go back to the previous plan", dict(kind="undo")),
    ("Why not PewDiePie?", dict(kind="question", creators=["PewDiePie"])), ("why is Ward in the plan?", dict(kind="question", creators=["Ward"])), ("why didn't you pick Mumbo Jumbo", dict(kind="question", creators=["Mumbo Jumbo"])), ("Which creator is the riskiest?", dict(kind="question")), ("does this include 2 posts from Ward?", dict(kind="question", creators=["Ward"])),
    ("What is the chance we lose money?", dict(kind="question")), ("Should I approve this?", dict(kind="question")), ("ok go ahead", dict(kind="approve")), ("I don't approve this", dict()), ("lock it in", dict(kind="approve")),
]

# Found by an independent reviewer trying to break the app: each of these was once misread.
REVIEW = [
    ("Looks great, but the budget is too high", dict()), ("theek hai lekin budget zyada hai", dict()), ("Please confirm the posting dates", dict()), ("Can you confirm the total cost", dict()), ("Before I approve, explain the risk", dict()), ("I'll approve it later", dict()),
    ("Get approval from finance first", dict()), ("Looks good except GamerBoy", dict()), ("The budget looks good, now show me fewer creators", dict(max_creators=7)), ("Looks good but it is too expensive", dict()), ("Yes, approve the plan", dict(kind="approve")), ("perfect, go ahead", dict(kind="approve")),
    ("Don't remove GamerBoy", dict()), ("Never remove GamerBoy", dict()), ("GamerBoy ko mat hatao", dict()), ("Drop everyone except GamerBoy", dict()), ("Cap each creator at 12.5%", dict(max_percent_per_creator=12.5)),
    ("Increase the budget by 12.5%", dict(budget=1125000)), ("Reduce the budget by 7.5 percent", dict(budget=925000)), ("Change budget from 10 lakh to 6 lakh", dict(budget=600000)), ("10,00,000 se 8,00,000 kar do", dict(budget=800000)), ("not 6 lakh, 8 lakh", dict(budget=800000)),
    ("budget 2 lakh badha do", dict(budget=1200000)), ("2 lakh kam karo", dict(budget=800000)), ("Cut 1 lakh", dict(budget=900000)), ("Keep 2 lakh in reserve", dict()), ("Leave 1 lakh unspent", dict()), ("ek creator ko 2 lakh se zyada mat do", dict(max_rupees_per_creator=200000)),
    ("Don't spend more than 1 lakh on GamerBoy", dict()), ("Take 1 lakh from GamerBoy and give it to Ward", dict()), ("Target 20 lakh impressions", dict()), ("We spent 5 lakh last year", dict()), ("Budget is $10,000", dict()), ("I don't want more risk", dict(risk="safer")), ("don't take risks", dict(risk="safer")),
    ("zyada risk mat lo", dict(risk="safer")), ("No need to play it safe", dict(risk="bolder")), ("I don't need 10 creators", dict()), ("at least 2 posts per creator", dict()), ("don't give just one post to each creator", dict()), ("Max 1 post from GamerBoy", dict(cap_creator=[["GamerBoy", 1]])),
    ("use at least 2 big creators", dict()), ("Spend only 80% of the budget", dict(budget=800000)), ("Don't focus on beauty", dict()), ("Don't drop beauty", dict()), ("Focus on value for money", dict()), ("avoid risk", dict(risk="safer")), ("avoid small creators", dict()), ("go back to 10 lakh", dict(budget=1000000)), ("don't undo", dict()),
    ("5 to 8 creators", dict(min_creators=5, max_creators=8)), ("use fewer creators", dict(max_creators=7)), ("reduce the number of creators to 4", dict(max_creators=4)), ("increase creators to 9", dict(min_creators=9)), ("number of creators should be 6", dict(min_creators=6, max_creators=6)), ("remove 2 creators", dict(max_creators=7)),
    ("5 se zyada creators nahi", dict(max_creators=5)), ("6 creators rakho", dict(min_creators=6)), ("bade creators mat lo", dict(max_big_creators=0)), ("sirf chhote creators", dict(max_big_creators=0)), ("Budget ₹1 million", dict(budget=1000000)), ("raise budget to 2 million", dict(budget=2000000)), ("cut the budget by half", dict(budget=500000)),
    ("budget dugna kar do", dict(budget=2000000)), ("budget 20% kam karo", dict(budget=800000)), ("budget 20% badha do", dict(budget=1200000)), ("add fifty thousand to the budget", dict(budget=1050000)), ("ek creator pe 20% se zyada mat kharch karo", dict(max_percent_per_creator=20)), ("Replace Ward", dict(remove=["Ward"])), ("avoid GamerBoy", dict(remove=["GamerBoy"])),
    ("GamerBoy ki jagah Ward lo", dict(remove=["GamerBoy"], include=["Ward"])), ("risk kam karo", dict(risk="safer")), ("not too risky", dict(risk="safer")), ("add travel", dict(add_topics=["travel"])), ("no beauty", dict(remove_topics=["beauty"])),
]
REVIEW += [
    ("Hire at least 6 creators but nobody over a million followers and budget 9 lakh", dict(min_creators=6, max_big_creators=0, budget=900000)), ("Bump the total up to 12 lakh and hold everybody to one video", dict(budget=1200000, max_posts_per_creator=1)), ("Give me 60 creators for 1 lakh", dict(min_creators=60, budget=100000)),
    ("I only want one of the huge accounts with a million plus subscribers", dict(max_big_creators=1)), ("We can't have more than a single superstar with seven-figure followings", dict(max_big_creators=1)), ("Don't book anybody more than twice", dict(max_posts_per_creator=2)),
    ("Cap any single creator at a fifth of the budget", dict(max_percent_per_creator=20)), ("Trim the budget by a quarter", dict(budget=750000)), ("Drop the budget to 8 lakh and buy at most 1 post per creator", dict(budget=800000, max_posts_per_creator=1)),
]

REVIEW += [("budget 5 lakh aur 6 creators", dict(budget=500000, min_creators=6)), ("budget 5 lakh and 6 creators", dict(budget=500000, min_creators=6)), ("6 creators", dict(min_creators=6))]
# Limits inside a brief: what must be read, and nothing else
BRIEFS = [
    ("Gaming mouse, at least 6 creators, max 1 post each, budget 8 lakh, avoid horror", dict(min_creators=6, max_posts_per_creator=1), 800000),
    ("Launch of our phone. Budget 12 lakh. Use no more than 1 creator with over a million followers. At least 5 creators.", dict(max_big_creators=1, min_creators=5), 1200000),
    ("Skincare serum for women aged 25 to 40. No creator should get more than 25% of the budget.", dict(max_percent_per_creator=25), None),
    ("Protein bar, 8 lakh, minimum 5 creators, two posts each at most", dict(min_creators=5, max_posts_per_creator=2), 800000),
    ("A lunch box for kids, one post per creator, max 50000 per creator, cooking", dict(max_posts_per_creator=1, max_rupees_per_creator=50000), None),
    ("Budget 9 lakh. No creators above a million followers. Yoga mats for beginners", dict(max_big_creators=0), 900000),
    ("A tent for 4 people, for camping and hiking fans", {}, None), ("Single origin coffee, only for home brewers, at least 80% arabica", {}, None),
    ("A 3 in 1 beard trimmer under 2000 rupees for men, grooming channels. Budget 6 lakh", {}, 600000), ("Our app has 1 million users. Want gaming creators", {}, None),
    ("Sunscreen for daily use. Goal: reach first-time buyers. Audience: ages 18 to 30, interested in skincare, beauty. Avoid medical claims.", {}, None),
]
