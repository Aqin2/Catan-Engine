import './App.css'
import 'bootstrap/dist/css/bootstrap.min.css'
import Board from './Board'
import { useState, useEffect } from 'react'
import type { game } from './types' 
import { Button } from 'react-bootstrap'
import FileUpload from './FileUpload'




function App() {
  const [socket, setSocket] = useState<WebSocket | null>(null);
  const [game, setGame] = useState<game | null>(null);



  useEffect(() => {
    const ws = new WebSocket("ws://localhost:8000/ws");

    ws.onopen = () => setSocket(ws);
    ws.onclose = () => setSocket(null);


    ws.onmessage = (event) => {
      let game: game = JSON.parse(event.data);
      
      setGame(game);
      game.info.forEach((x) => console.log(x));
    };


    return () => {
      if (ws.readyState == WebSocket.OPEN)
        ws.close();
    };
  }, []);

  return (
    <div style={{
      display: 'flex',
      flexDirection: 'column'
    }}>
      <Board
        game={game ? game : undefined}
        width={600}
        onTileClick={() => {}}
        onEdgeClick={() => {}}
        onNodeClick={() => {}}
      />
      <div>
        <Button variant='outline-light' className='me-2 game-button' onClick={() => socket?.send('prev')}>Prev</Button>
        <Button variant='outline-light' className='me-2 game-button' onClick={() => socket?.send('next')}>Next</Button>
      </div>
      <div>
        <FileUpload uploadUrl='http://127.0.0.1:8000'/>
      </div>
      {game ? <div>
        {Object.entries(game.players).map(([name, player], i) => {
          return <div key={`player_${i}`}>
            <h1>{name}</h1>
            <p>
              {JSON.stringify(player.resources)} 
            </p>
            <p>
              {JSON.stringify(player.dev_cards)}
            </p>
          </div>
        })}


      </div> : <></>}
      

    </div>
  )
}

export default App;
