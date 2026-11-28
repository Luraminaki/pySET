<template>
  <BCard
    img-src="/Set-game-cards.png"
    img-alt="Set-game-cards"
    img-placement="top"
    tag="article"
  >
    <!-- A div: the default <p> can't hold headings or lists. -->
    <BCardText tag="div">
      <h2>pySET QUICK START</h2>
      <ul>
        <li>Press <b>⊕ Add player</b> to add player to the game (input a player name and a color). The game will not start without at least one player.</li>
        <li>To delete a player, click on the player name, and hit the <b>DELETE PLAYER</b> button.</li>
        <li>Press <b>START</b> to initiate the game and reveal the cards.</li>
        <li>Press <b>PAUSE</b> to pause the game and hide the cards.</li>
        <li>Press <b>RESUME</b> to resume the game where you left it.</li>
        <li>Press <b>HINT</b> to reveal a valid SET.</li>
        <li>Press <b>SET!</b> if you have found a valid set of cards, click on the cards before the submitting timer runs out, and press <b>Submit SET</b> when done selecting.</li>
        <li>Press <b>RESET</b> if you want to reset the game (<b>SOFT</b> will keep the current player(s), <b>HARD</b> will not).</li>
        <li>Submitting an invalid SET, or failing to submit a SET on time, results in a penalty: a notice pops up, and that player can't submit another SET until the penalty bar runs out (pauses don't count).</li>
      </ul>

      <h2>HISTORY</h2>
      <p><b>SET!</b> is a real-time card game designed by <b>Marsha Falco</b> in 1974.</p>
      <p>The game evolved out of a coding system that the designer used in her job as a geneticist. The shapes are based on those in ISO 5807.</p>
      <p><b>SET!</b> won American Mensa's Mensa Select award in 1991 and placed 9th in the 1995 Deutscher Spiele Preis.</p>

      <h2>PREPARATIONS</h2>
      <p>The game can be played alone or in group.</p>
      <p>The deck consists of 81 unique cards that vary in four features across three possibilities for each kind of feature: number of shapes (one, two, or three), shape (diamond, squiggle, oval), shading (solid, striped, or open), and color (red, green, or purple).</p>
      <p>Each possible combination of features (e.g. a card with three striped green diamonds) appears as a card precisely once in the deck.</p>

      <h2>RULES</h2>
      <p>A set consists of three cards satisfying all of these conditions:</p>
      <ul>
        <li>They all have the same number or have three different numbers.</li>
        <li>They all have the same shape or have three different shapes.</li>
        <li>They all have the same shading or have three different shadings.</li>
        <li>They all have the same color or have three different colors.</li>
      </ul>

      <h3>TL;DR</h3>
      <p>The rules of <b>SET!</b> are summarized by: If you can sort a group of three cards into "two of ____ and one of ____", then it is <b>not</b> a set.</p>

      <h2>MORE?</h2>
      <p>If you are curious about the game, you can find more about <b>SET!</b> <a href="https://en.wikipedia.org/wiki/Set_(card_game)">here</a>.</p>
      <p>If you want to have a look at the source code, want to help or report a bug, you can do it <a href="https://github.com/Luraminaki/pySET">here</a>.</p>
    </BCardText>
  </BCard>
</template>
