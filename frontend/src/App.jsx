import { useState, useRef, useEffect } from 'react'
import axios from 'axios'
import './App.css'

function App() {
  const [isRecording, setIsRecording] = useState(false)
  const [isProcessing, setIsProcessing] = useState(false)
  const [statusMessage, setStatusMessage] = useState('点击按钮开始录音')
  const [audioURL, setAudioURL] = useState(null)
  
  const mediaRecorderRef = useRef(null)
  const audioChunksRef = useRef([])
  const audioPlayerRef = useRef(null)

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const mediaRecorder = new MediaRecorder(stream)
      mediaRecorderRef.current = mediaRecorder
      audioChunksRef.current = []

      mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data)
        }
      }

      mediaRecorder.onstop = async () => {
        const audioBlob = new Blob(audioChunksRef.current, { type: 'audio/webm' })
        await handleAudioUpload(audioBlob)
        
        stream.getTracks().forEach(track => track.stop())
      }

      mediaRecorder.start()
      setIsRecording(true)
      setStatusMessage('正在录音中... 请说出你和朋友的位置')
    } catch (error) {
      console.error('录音失败:', error)
      setStatusMessage('录音失败，请检查麦克风权限')
    }
  }

  const stopRecording = () => {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stop()
      setIsRecording(false)
      setStatusMessage('录音结束，正在处理...')
    }
  }

  const handleAudioUpload = async (audioBlob) => {
    setIsProcessing(true)
    setStatusMessage('🔄 正在上传音频并处理...')
    // 清空之前的音频
    setAudioURL(null)

    try {
      const formData = new FormData()
      formData.append('audio', audioBlob, 'recording.webm')

      // 调用完整流程接口：ASR → Deepseek → 高德 MCP → Deepseek → TTS
      const response = await axios.post('/api/process-audio', formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
        responseType: 'blob'
      })

      console.log('处理成功')
      
      // 创建音频 Blob 并播放
      const audioBlobResponse = new Blob([response.data], { type: 'audio/mpeg' })
      const audioUrl = URL.createObjectURL(audioBlobResponse)
      setAudioURL(audioUrl)
      setStatusMessage('✅ 处理完成！正在播放推荐结果...')
      
      // 延迟一下再自动播放，确保音频加载完成
      setTimeout(() => {
        if (audioPlayerRef.current) {
          audioPlayerRef.current.src = audioUrl
          audioPlayerRef.current.play().catch(err => {
            console.warn('自动播放失败:', err)
            setStatusMessage('✅ 处理完成！请点击下方播放器播放')
          })
        }
      }, 100)
    } catch (error) {
      console.error('处理失败:', error)
      const errorMsg = error.response?.data?.detail || error.message
      setStatusMessage(`❌ 处理失败: ${errorMsg}`)
    } finally {
      setIsProcessing(false)
    }
  }

  const handleAudioEnded = () => {
    setStatusMessage('✅ 播放完成，点击按钮重新录音')
  }

  const handleAudioPlay = () => {
    setStatusMessage('🔊 正在播放推荐结果...')
  }

  const handleAudioPause = () => {
    setStatusMessage('⏸️ 播放已暂停')
  }

  useEffect(() => {
    return () => {
      if (audioURL) {
        URL.revokeObjectURL(audioURL)
      }
    }
  }, [audioURL])

  return (
    <div className="app-container">
      <div className="card">
        <h1>🎯 最佳相遇地点</h1>
        <p className="subtitle">说出你和朋友的位置，我来推荐相遇地点</p>
        
        <div className="status-box">
          <p className="status-text">{statusMessage}</p>
        </div>

        <div className="controls">
          {!isRecording && !isProcessing && (
            <button 
              className="record-button start"
              onClick={startRecording}
            >
              🎤 开始录音
            </button>
          )}
          
          {isRecording && (
            <button 
              className="record-button stop"
              onClick={stopRecording}
            >
              ⏹️ 停止录音
            </button>
          )}
          
          {isProcessing && (
            <div className="loading">
              <div className="spinner"></div>
              <p>处理中...</p>
            </div>
          )}
        </div>

        <audio 
          ref={audioPlayerRef}
          onEnded={handleAudioEnded}
          style={{ display: 'none' }}
        />

        {audioURL && (
          <div className="audio-player-container">
            <div className="player-header">
              <span className="player-icon">🎵</span>
              <p className="player-label">AI 推荐语音</p>
            </div>
            <audio 
              controls 
              src={audioURL}
              className="audio-player"
              onPlay={handleAudioPlay}
              onPause={handleAudioPause}
              onEnded={handleAudioEnded}
            >
              您的浏览器不支持音频播放
            </audio>
            <p className="player-hint">💡 可以拖动进度条重复播放</p>
          </div>
        )}
      </div>

      <div className="footer">
        <p className="hint">💡 示例：我在国贸，朋友在中关村</p>
      </div>
    </div>
  )
}

export default App
