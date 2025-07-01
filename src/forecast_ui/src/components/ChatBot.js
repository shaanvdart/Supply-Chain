import React from 'react';
import { Widget } from 'react-chat-widget';
import 'react-chat-widget/lib/styles.css';

const ChatBot = () => {
  const handleNewUserMessage = (newMessage) => {
    console.log('New message: ', newMessage);
    
    // You can integrate your backend for contextual replies.
    // For now, we'll log the message and simulate a response.
  };

  return (
    <div>
      <Widget
        handleNewUserMessage={handleNewUserMessage}
        title="AI Supply Chain Assistant"
        subtitle="Ask me about forecasts, inventory, or supply chain insights"
      />
    </div>
  );
};

export default ChatBot;
