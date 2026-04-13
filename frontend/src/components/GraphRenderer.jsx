import { Bar, Line, Pie } from 'react-chartjs-2'
import { Chart as ChartJS, CategoryScale, LinearScale, BarElement, LineElement, PointElement, Tooltip, Legend, ArcElement } from 'chart.js'

ChartJS.register(CategoryScale, LinearScale, BarElement, LineElement, PointElement, Tooltip, Legend, ArcElement)

function GraphRenderer({ graphSpec }) {
  if (!graphSpec) {
    return <div style={{ marginTop: 20 }}>No graph yet. Ask a question to visualize</div>
  }

  if (graphSpec.graphType === 'table') {
    const rows = graphSpec.data || []
    const headers = rows.length > 0 ? Object.keys(rows[0]) : []

    return (
      <div style={{ marginTop: 20 }}>
        <h3>Table Output</h3>
        <div style={{ overflowX: 'auto', maxHeight: 360, overflowY: 'auto', border: '1px solid #ddd' }}>
          <table style={{ borderCollapse: 'collapse', width: '100%' }}>
            <thead>
              <tr>
                {headers.map((header) => (
                  <th key={header} style={{ border: '1px solid #ccc', padding: '8px', background: '#f0f0f0' }}>
                    {header}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, rowIndex) => (
                <tr key={rowIndex} style={{ background: rowIndex % 2 === 0 ? '#fff' : '#fafafa' }}>
                  {headers.map((header) => (
                    <td key={header} style={{ border: '1px solid #ccc', padding: '8px' }}>
                      {row[header] ?? '-'}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    )
  }

  const rows = graphSpec.data || []
  const xKey = graphSpec.mapping?.x
  const yKey = graphSpec.mapping?.y

  const labels = rows.map((r) => r[xKey])
  const values = rows.map((r) => Number(r[yKey] ?? 0))

  const data = {
    labels,
    datasets: [
      {
        label: graphSpec.title || `${yKey} by ${xKey}`,
        data: values,
        backgroundColor: 'rgba(54, 162, 235, 0.5)',
        borderColor: 'rgba(54, 162, 235, 1)',
        borderWidth: 1,
      },
    ],
  }

  const chartOptions = {
    responsive: true,
    maintainAspectRatio: true,
  }

  return (
    <div style={{ marginTop: 20 }}>
      <h3>{graphSpec.title || 'Generated chart'}</h3>
      {graphSpec.graphType === 'bar' && <Bar data={data} options={chartOptions} />}
      {graphSpec.graphType === 'line' && <Line data={data} options={chartOptions} />}
      {graphSpec.graphType === 'pie' && (
        <div style={{ width: '400px', height: '400px', margin: '0 auto' }}>
          <Pie data={data} options={chartOptions} />
        </div>
      )}
    </div>
  )
}

export default GraphRenderer
