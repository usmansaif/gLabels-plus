//  ClaudeActivity.hpp
//
//  Copyright (C) 2026  gLabels Plus contributors
//
//  This file is part of gLabels-qt.
//
//  gLabels-qt is free software: you can redistribute it and/or modify
//  it under the terms of the GNU General Public License as published by
//  the Free Software Foundation, either version 3 of the License, or
//  (at your option) any later version.
//
//  gLabels-qt is distributed in the hope that it will be useful,
//  but WITHOUT ANY WARRANTY; without even the implied warranty of
//  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
//  GNU General Public License for more details.
//
//  You should have received a copy of the GNU General Public License
//  along with gLabels-qt.  If not, see <http://www.gnu.org/licenses/>.
//

#ifndef ClaudeActivity_hpp
#define ClaudeActivity_hpp


#include <QElapsedTimer>
#include <QFrame>
#include <QTimer>

class QLabel;


namespace glabels
{

        ///
        /// Shows that Claude is working: a spinner, what it is doing and for how long.
        ///
        /// Used as a row in the chat panel, and floating at the top of the label
        /// editor's viewport, where it leaves the mouse to the editor.
        ///
        class ClaudeActivity : public QFrame
        {
                Q_OBJECT

        public:
                enum Style { Row, Floating };

                explicit ClaudeActivity( Style style, QWidget* parent = nullptr );

                void start( const QString& text );
                void setText( const QString& text );
                void stop();

        protected:
                bool eventFilter( QObject* watched, QEvent* event ) override;

        private:
                void updateTime();
                void place();

                Style         mStyle;
                QWidget*      mSpinner;
                QLabel*       mText;
                QLabel*       mTime;
                QElapsedTimer mElapsed;
                QTimer        mTimer;
        };

}


#endif // ClaudeActivity_hpp
