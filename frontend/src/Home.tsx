function Home() {
    return (
        <div>
            <h1 className="text-3xl font-bold mb-4">Welcome to Talk Couch!</h1>
            <p className="text-lg text-gray-700 mb-6">
                Your personal space to practice and improve spoken English, structured thinking, and high-stakes communication.
            </p>
            <p className="mb-4">
                Use the sidebar on the left to choose a practice mode:
            </p>
            <ul className="list-disc list-inside space-y-2 text-gray-800">
                <li><strong>JAM:</strong> Speak on a topic for one minute without hesitation, repetition, or deviation.</li>
                <li><strong>Interview (STAR):</strong> Practice behavioral interview answers scored on Situation, Task, Action, and Result with a follow-up drill.</li>
                <li><strong>Debate:</strong> Defend an assigned stance across two rounds against an AI counter-argument.</li>
                <li><strong>Roleplay:</strong> Navigate multi-turn workplace conversations (deadlines, clients, pitches, negotiations) and get a coaching debrief.</li>
                <li><strong>Jumble:</strong> Unscramble sentences to sharpen grammar and sentence structure.</li>
                <li><strong>Speech:</strong> Listen to a sentence in your chosen accent and repeat it with clear pronunciation.</li>
                <li><strong>Scenario:</strong> Respond to a real-life situation and explain what you would do.</li>
                <li><strong>Summary:</strong> Listen to a paragraph and explain the key points in your own words.</li>
            </ul>
            <p className="mt-6 text-sm text-gray-600">
                Track your WPM pacing and filler-word trends under <strong>History</strong>, and configure your API key, difficulty level, and TTS accent in <strong>Settings</strong>.
            </p>
        </div>
    );
}

export default Home;
