import { FormEvent, useEffect, useState } from "react";
import axios from "axios";
import { Navbar } from "../components/Navbar";
import { useAuth } from "../auth/AuthContext";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

interface QuizQuestion {
  id: number;
  question: string;
  options: string[];
  correct_index: number;
}

interface GetQuizResponse {
  topic: string;
  questions: QuizQuestion[];
}

interface QuizSubmitResponse {
  topic: string;
  score: number;
  total: number;
  xp_gained: number;
  new_xp: number;
  new_level: number;
}

export const QuizPage = () => {
  const [topic, setTopic] = useState("python");
  const [questions, setQuestions] = useState<QuizQuestion[]>([]);
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<QuizSubmitResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { user } = useAuth();

  const loadQuestions = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await axios.get<GetQuizResponse>(`${API_BASE}/quiz/questions`, { params: { topic } });
      setQuestions(res.data.questions);
      setAnswers({});
      setResult(null);
    } catch (err: any) {
      setError(err.response?.data?.detail ?? "Failed to load quiz.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadQuestions();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [topic]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const payload = {
        topic,
        answers: Object.entries(answers).map(([questionId, selected_index]) => ({
          question_id: Number(questionId),
          selected_index
        }))
      };
      const res = await axios.post<QuizSubmitResponse>(`${API_BASE}/quiz/submit`, payload);
      setResult(res.data);
    } catch (err: any) {
      if (err.response?.status === 401) {
        setError("Not authenticated. Please log in.");
      } else {
        setError(err.response?.data?.detail ?? "Failed to submit quiz.");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page">
      <Navbar />
      <main className="content">
        <h2>Skill Quiz</h2>
        <p className="muted">Test your fundamentals and track your progress over time.</p>

        <form className="card form" onSubmit={handleSubmit}>
          {!user && (
            <div className="muted">
              You can take the quiz anonymously, but <strong>log in</strong> to track
              your progress and earn XP.
            </div>
          )}
          <div className="field">
            <label>Topic</label>
            <select value={topic} onChange={e => setTopic(e.target.value)}>
              <option value="python">Python</option>
              <option value="web">Web</option>
              <option value="c">C</option>
              <option value="java">Java</option>
              <option value="cpp">C++</option>
              <option value="ds">Data Structures</option>
              <option value="dbms">DBMS</option>
            </select>
          </div>

          <div className="field">
            <label>Questions</label>
            {questions.map(q => (
              <div key={q.id} className="quiz-question">
                <p>{q.question}</p>
                <div className="quiz-options">
                  {q.options.map((opt, idx) => (
                    <label key={opt} className="quiz-option">
                      <input
                        type="radio"
                        name={`q-${q.id}`}
                        checked={answers[q.id] === idx}
                        onChange={() =>
                          setAnswers(prev => ({
                            ...prev,
                            [q.id]: idx
                          }))
                        }
                      />
                      <span>{opt}</span>
                    </label>
                  ))}
                </div>
              </div>
            ))}
          </div>

          {error && <div className="error">{error}</div>}
          <button className="primary" type="submit" disabled={loading || questions.length === 0}>
            {loading ? "Submitting..." : "Submit quiz"}
          </button>
        </form>

        {result && (
          <section className="mt-lg card">
            <h3>Result</h3>
            <p>
              You scored {result.score} / {result.total} ({Math.round((result.score / result.total) * 100)}%)
            </p>
            <p>
              <strong>XP gained:</strong> {result.xp_gained}
            </p>
            <p>
              <strong>New XP total:</strong> {result.new_xp} (Level {result.new_level})
            </p>
            <button className="secondary" onClick={loadQuestions} disabled={loading}>
              {loading ? "Loading..." : "Want another quiz?"}
            </button>
          </section>
        )}
      </main>
    </div>
  );
};

