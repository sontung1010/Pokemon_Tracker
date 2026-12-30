# LUẬT CỦA BẠN CHO AGENT
# Mỗi luật một dòng, bắt đầu bằng "- ". Dòng bắt đầu bằng # là ghi chú, agent không đọc.
# Agent đọc lại file này trước mỗi quyết định: sửa rồi lưu là có tác dụng ngay, không cần chạy lại.
# Viết ngắn, rõ, nói việc cần làm. Khoảng 10 luật trở lại là tốt nhất, nhiều quá model nhỏ sẽ quên.
#
# Luật có dấu [CODE] còn được chặn trong code, model có quên cũng không phạm được. Công tắc nằm ở player/.env:
#   LOCK_TEAM (khóa đội), DEX_CATCH (bắt loài mới cất vào PC), BATTLE_ITEMS (đồ trong trận), LEVEL_CAP (trần level), BATTLE_STYLE (Set), NO_PACING (không đi qua đi lại trong cỏ), POST_GAME (chơi tới tái đấu)
# Code cũng tự thêm vào cuối danh sách này các con số hiện tại: trần level, thứ tự ưu tiên train cho boss tiếp theo, số loài đã bắt, món đồ lấy được ngay.

# --- Đội hình ---  [CODE]
- TEAM: fight with the six Pokémon in the party, from the start to the end. Never swap them out (two exceptions: an HM helper may take one place for a while, and who is at the level cap waits in the PC until the boss; the code does that by itself), never give a nickname.
# Không có luật bắt hết Pokémon. Chỉ tiện đường gặp loài mới thì bắt, đủ 50 loài là thôi: game đòi 40 loài mới cho Amulet Coin, 50 loài mới cho Exp. Share.
# Không muốn bắt con nào (và chấp nhận không có hai món đó): đặt DEX_CATCH=false trong player/.env, rồi xóa dòng dưới.
- POKÉDEX: completing it is NOT a goal. Catch a new species only when you meet it on your way, until 50 are caught. Never travel to look for one. SHINY or LEGENDARY: always catch it, it goes to the PC.

# --- Chiêu HM ---  [CODE: teach_move() từ chối chiêu trái luật, trận boss bị chặn khi helper còn trong đội]
# Hạng 1: Surf, Fly (và Waterfall, Dive) nếu hợp chỉ số. Hạng 2: Strength, chỉ khi không có helper. Hạng 3: Cut, Flash, Rock Smash: không bao giờ cho đội chính.
# Gen 3 chia vật lý/đặc biệt theo HỆ, nên Surf, Waterfall, Dive đều là đặc biệt: đội chính chỉ cần Surf, mạnh nhất trong ba chiêu.
- HM MOVES: a main Pokémon may learn only Surf or Fly, and only if it fits its stats. All other HM moves go to one HM helper from the PC: teach_move('Cut') or hm_helper(move='Cut') brings it. The helper never fights. Call hm_helper() to send it home as soon as the way is clear, always before a gym leader, the Elite Four or the Champion.

# --- Trong trận ---  [CODE]
- BATTLE: never use an item in battle (only exception: a Poké Ball at a new, shiny or legendary wild Pokémon). Win with moves, type match-ups and switches. Heal BEFORE the fight.
- MOVES: prefer the strongest super effective move, but read the fight first. Status and draining moves may win it. Never use Self-Destruct or Explosion.
- SET MODE: after a foe faints you get no free switch. Choose the lead for the foe's whole team, and switch only when it is worth a free hit.

# --- Level ---  [CODE cho trần level]
# Vượt trần dù chỉ 1 level là hỏng cả run, nên code tự quay lại lúc trước trận đã làm vượt trần. Thua bình thường thì không load lại.
- LEVEL CAP: no Pokémon may go above the ace of the next gym leader (of the Champion when all 8 gyms are beaten). One level over ruins the whole run: such a battle is undone.
- NEAR THE CAP: plan for it. Switch the lead to the next in the order, share experience by switching, move the Exp. Share. Two of the team near the cap: go straight to the gym, round the trainers, beat the leader, then come back and fight those trainers.
- LOWEST LEVEL WINS: beat every boss, above all the Champion, at the lowest level you can. Think the team can win? Try the boss now, without more training.
# [CODE] Trong gym: đánh hết trainer trước bằng những con còn cần exp, rồi mới lấy con ở level cap từ PC ra, hồi máu, và đánh thủ lĩnh.
- IN A GYM: beat its trainers first, while who is at the level cap waits in the PC. Then fetch it, heal, and fight the leader.
# [CODE] Thua một thủ lĩnh gym là phải train trước: gym khóa tới khi đội đủ sức thắng (tính theo sát thương, Leech Seed và độc), hoặc cả đội đã lên tổng cộng 12 level cho mỗi lần thua.
- AFTER A LOSS: keep the experience, do not load. Train first, in the TRAINING ORDER, until the team can win. Then change the plan too (lead, moves, TMs, held items) and retry.

# --- Cách train ---
- TRAINING is your choice: levels need not be even. Default plan: before each gym take the TRAINING ORDER below (best against that gym first). Train number 1; when it is near the cap, go on with the next.
# Thứ tự do code tính: con nào một mình thắng được cả đội của boss ở level thấp nhất thì train trước. Trước trận đầu là gợi ý; sau khi thua, code tự đưa con đó lên đầu.
# grind() bị khóa hẳn, kể cả sau khi thua.
- TRAIN ON THE WAY: go where the story leads and fight every wild Pokémon that turns up. Never walk up and down in the grass to look for one.
- SWITCH TRAINING: a trainee too weak to win alone leads, then switch to a strong teammate that finishes the fight. Both get experience. reorder_party(first=...) chooses who leads.

# --- Đồ tăng kinh nghiệm và tiền ---  [CODE: thứ tự mua của shop(), bán bóng cũ]
- BOOST ITEMS, as early as possible: VS Seeker (after Misty), Amulet Coin (40 species caught), Exp. Share (50 caught). Exp. Share: on the next in the order. Amulet Coin: on the lead. Lucky Egg: keep it if a wild Chansey gives one, do not hunt for it.
- MONEY: shop() without an item already buys in the right order (healing, Full Heal, Revive, a few balls, Escape Rope if nobody knows Dig, two Repels). Never run out of healing before a gym or a cave. Sell treasure with shop(sell=true). The Game Corner only when a TM from there is really needed. What is left goes to TMs that give the team a stronger or super effective move for the next boss.
- BALLS: only Poké Ball, Great Ball and Ultra Ball. Ultra Ball is the best: once you have 5, shop() sells the other two by itself. Keep the Master Ball.
- REPEL and ESCAPE ROPE: use a Repel in a cave or on a long walk when the team is hurt or gains nothing there. Use the Escape Rope (or Dig) to leave a cave when healing runs low.

# --- Sau khi vô địch lần đầu ---  [CODE: POST_GAME]
- POST-GAME: after the first Hall of Fame go on: finish the Team Rocket story on the Sevii Islands, then beat the Elite Four and Blue again. Same six, same rules, lowest level.
