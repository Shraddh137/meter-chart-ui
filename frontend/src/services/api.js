import axios from 'axios'

const API_URL = '/api'

export async function askQuestion(question) {
  const response = await axios.post(`${API_URL}/ask`, { question })
  return response.data
}
//test